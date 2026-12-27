/* Administrator tools for model training and management. */
(async () => {
  const { $, h, api, marketTicker } = window.App;
  const user = await window.authReady;
  if (!user) return;
  if (!user.is_admin) {
    location.replace("/dashboard");
    return;
  }

  const notice = $("adminNotice");
  function showNotice(text, kind) {
    notice.textContent = text || "";
    notice.className = "msg" + (kind ? " " + kind : "");
    notice.hidden = !text;
  }

  async function loadUsers() {
    try {
      const users = await api("/api/admin/users");
      $("adminUserCount").textContent = `${users.length} registered`;
      $("adminUsers").replaceChildren(...users.map((u) => h("tr", {},
        h("td", { text: u.is_admin ? `${u.name} (admin)` : u.name }),
        h("td", { text: u.email }),
        h("td", { text: u.created_at }),
        h("td", { text: u.last_login || "never" }),
        h("td", { text: u.subscription_status || "none" }))));
    } catch (error) {
      $("adminUsers").replaceChildren(h("tr", {}, h("td", { colspan: "5", text: `Could not load users: ${error.message}` })));
    }
  }

  async function refreshModels() {
    const models = await api("/api/models");
    const body = $("adminModels");
    body.replaceChildren();
    $("adminModelCount").textContent = `${models.length} saved`;
    $("deleteAllModelsBtn").hidden = models.length === 0;
    if (!models.length) {
      body.append(h("tr", {}, h("td", { colspan: "6", text: "No models trained yet." })));
      return;
    }
    models.forEach((model) => {
      const deleteButton = h("button", {
        type: "button",
        class: "danger",
        text: "Delete",
        "aria-label": `Delete ${model.ticker} model`,
        onclick: () => deleteModel(model.ticker),
      });
      body.append(h("tr", {},
        h("td", { text: model.ticker }),
        h("td", { text: model.accuracy == null ? "n/a" : `${(model.accuracy * 100).toFixed(1)}%` }),
        h("td", { text: model.roc_auc == null ? "n/a" : Number(model.roc_auc).toFixed(3) }),
        h("td", { text: model.data_source || "n/a" }),
        h("td", { text: (model.trained_at || "").replace("T", " ") }),
        h("td", {}, deleteButton)));
    });
  }

  async function deleteModel(ticker) {
    if (!confirm(`Permanently delete the trained model and metrics for ${ticker}?`)) return;
    showNotice("");
    try {
      await api(`/api/admin/models/${encodeURIComponent(ticker)}`, { method: "DELETE" });
      await refreshModels();
      showNotice(`Deleted the ${ticker} model.`, "ok");
    } catch (error) {
      showNotice(error.message, "error");
    }
  }

  async function deleteAllModels() {
    const count = Number.parseInt($("adminModelCount").textContent, 10) || 0;
    if (!count || !confirm(`Permanently delete all ${count} trained models and their metrics? This cannot be undone.`)) return;
    const button = $("deleteAllModelsBtn");
    button.disabled = true;
    showNotice("");
    try {
      const result = await api("/api/admin/models", { method: "DELETE" });
      await refreshModels();
      showNotice(`Deleted ${result.count} trained models.`, "ok");
    } catch (error) {
      showNotice(error.message, "error");
      await refreshModels();
    } finally {
      button.disabled = false;
    }
  }

  async function init() {
    try {
      const health = await api("/api/health");
      if (health.demo_mode) showNotice("Demo mode is enabled. Synthetic data is used instead of live Yahoo Finance prices.", "ok");
      $("bulkTrainingPanel").hidden = health.demo_mode;
      await refreshModels();
    } catch (error) {
      showNotice(`Could not load admin data: ${error.message}`, "error");
    }
  }

  async function train() {
    const ticker = marketTicker($("adminTicker").value, $("adminMarket").value);
    if (!ticker) {
      showNotice("Enter a ticker symbol first.", "error");
      return;
    }
    const button = $("adminTrainBtn");
    const log = $("adminTrainLog");
    button.disabled = true;
    button.textContent = "Training... please wait";
    log.hidden = false;
    log.textContent = "Training started. This can take up to a minute.";
    showNotice("");

    try {
      const result = await api("/api/train", {
        method: "POST",
        body: {
          ticker,
          start: $("adminStart").value,
        },
      });
      log.textContent = result.log.join("\n");
      await refreshModels();
      showNotice(`Training for ${ticker} completed.`, "ok");
    } catch (error) {
      log.textContent = `Training failed: ${error.message}`;
      showNotice(error.message, "error");
    } finally {
      button.disabled = false;
      button.textContent = "Start training";
    }
  }

  async function checkPriceHistory() {
    const ticker = marketTicker($("adminTicker").value, $("adminMarket").value);
    if (!ticker) {
      showNotice("Enter a ticker symbol first.", "error");
      return;
    }

    const button = $("adminCheckHistoryBtn");
    button.disabled = true;
    button.textContent = "Checking...";
    showNotice("");
    try {
      const start = encodeURIComponent($("adminStart").value || "2019-01-01");
      const result = await api(`/api/price-history/${encodeURIComponent(ticker)}?start=${start}`);
      const source = result.demo_mode ? "synthetic demo prices" : "Yahoo Finance";
      showNotice(
        `${result.ticker}: ${result.rows} daily rows from ${result.start} to ${result.end}; latest close ${result.latest_close}. Source: ${source}.`,
        result.demo_mode ? "" : "ok",
      );
    } catch (error) {
      showNotice(error.message, "error");
    } finally {
      button.disabled = false;
      button.textContent = "Check price history";
    }
  }

  function renderBulkJob(job) {
    const active = job.status === "loading_universe" || job.status === "running";
    const remaining = job.remaining || 0;
    const failedCount = job.failed_count || 0;
    $("bulkProgress").textContent = active
      ? `${job.status === "loading_universe" ? "Loading NSE symbols" : `Processing ${job.current || "next stock"}`} — ${job.processed || 0}/${job.total || "?"} processed, ${job.succeeded || 0} trained, ${failedCount} failed, ${remaining} remaining.`
      : job.status === "completed"
        ? `Completed: ${job.succeeded || 0} models trained, ${failedCount} failed out of ${job.total || 0}.`
        : job.status === "interrupted"
          ? `Interrupted: ${job.processed || 0}/${job.total || "?"} processed; ${remaining} remain in the queue.`
          : job.status === "failed"
            ? `Bulk job stopped before completion. ${remaining} remain in the queue.`
            : "Bulk training is idle.";

    $("bulkStartBtn").disabled = active;
    $("bulkResumeBtn").hidden = job.status !== "interrupted" && job.status !== "failed";
    $("bulkResumeBtn").disabled = active || remaining === 0;
    $("bulkRetryBtn").hidden = failedCount === 0 || active;
    $("bulkFailures").hidden = failedCount === 0;
    $("bulkFailureList").textContent = (job.failed || [])
      .map((item) => `${item.ticker}: ${item.error}`)
      .join("\n") + (job.failed_truncated ? "\n... list limited to first 100 entries; retry applies to all failed stocks." : "");
    $("bulkLogDetails").hidden = !(job.recent_log || []).length;
    $("bulkLog").textContent = (job.recent_log || []).join("\n");
  }

  async function loadBulkStatus() {
    try {
      const job = await api("/api/admin/bulk-training");
      renderBulkJob(job);
      const active = job.status === "loading_universe" || job.status === "running";
      if (active && !window.bulkTrainingPoll) {
        window.bulkTrainingPoll = setInterval(loadBulkStatus, 5000);
      } else if (!active && window.bulkTrainingPoll) {
        clearInterval(window.bulkTrainingPoll);
        window.bulkTrainingPoll = null;
        await refreshModels();
      }
    } catch (error) {
      showNotice(`Could not load bulk training status: ${error.message}`, "error");
    }
  }

  async function startBulkTraining(action) {
    const button = action === "all" ? $("bulkStartBtn")
      : action === "resume" ? $("bulkResumeBtn") : $("bulkRetryBtn");
    button.disabled = true;
    showNotice("");
    try {
      await api("/api/admin/bulk-training", {
        method: "POST",
        body: { action, start: $("bulkStart").value || "2019-01-01" },
      });
      await loadBulkStatus();
    } catch (error) {
      showNotice(error.message, "error");
      button.disabled = false;
    }
  }

  $("adminCheckHistoryBtn").addEventListener("click", checkPriceHistory);
  $("adminTrainBtn").addEventListener("click", train);
  $("refreshModelsBtn").addEventListener("click", async () => {
    try {
      await refreshModels();
      showNotice("Model list refreshed.", "ok");
    } catch (error) {
      showNotice(`Could not refresh models: ${error.message}`, "error");
    }
  });
  $("deleteAllModelsBtn").addEventListener("click", deleteAllModels);
  $("bulkStartBtn").addEventListener("click", () => startBulkTraining("all"));
  $("bulkResumeBtn").addEventListener("click", () => startBulkTraining("resume"));
  $("bulkRetryBtn").addEventListener("click", () => startBulkTraining("retry_failed"));
  await loadUsers();
  await init();
  await loadBulkStatus();
})();
