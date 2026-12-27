/* Dashboard: prediction, charts, watchlist, and (admin only) model training. */
(async () => {
  const { $, h, api, marketTicker } = window.App;
  const user = await window.authReady;
  if (!user) return;

  const charts = {};
  let demoMode = false;
  let watchlist = [];

  const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const fmtPct = (v, d = 1) => (v == null ? "n/a" : (v * 100).toFixed(d) + "%");
  const fmtSigned = (v, d = 2) => (v > 0 ? "+" : "") + v.toFixed(d);

  function showNotice(text, kind) {
    const n = $("notice");
    n.textContent = text || "";
    n.className = "msg" + (kind ? " " + kind : "");
    n.hidden = !text;
  }

  // ------------------------------------------------------------ startup
  async function init() {
    try {
      const health = await api("/api/health");
      demoMode = health.demo_mode;
      $("demoBadge").hidden = !demoMode;
      $("liveBadge").hidden = demoMode;
    } catch (_) {
      showNotice("Cannot reach the backend. Start it with: python backend/app.py", "error");
      return;
    }
<<<<<<< HEAD
    const plan = await api("/api/billing/status");
    if (!plan.can_use) return showLocked();
=======
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    await refreshWatchlist();
    if (watchlist.length) $("ticker").value = watchlist[0];
    $("trainingTicker").textContent = marketTicker($("ticker").value, $("market").value) || "this ticker";
    updateWatchButton();
    predict();
  }

<<<<<<< HEAD
  async function showLocked() {
    $("locked").hidden = false;
    ["predictBtn", "watchBtn", "trainToggle", "trainBtn", "ticker", "market"].forEach((id) => { $(id).disabled = true; });
    ["cards", "charts", "researchNote", "trainPanel"].forEach((id) => { $(id).hidden = true; });
    const rows = await api("/api/account/predictions?limit=100");
    $("savedEmpty").hidden = rows.length > 0;
    $("savedBody").replaceChildren(...rows.map((r) => h("tr", {},
      h("td", { text: r.ticker }), h("td", { text: r.as_of || "" }),
      h("td", { class: r.direction === "UP" ? "up" : "down", text: r.direction }),
      h("td", { text: (r.prob_up * 100).toFixed(1) + "%" }),
      h("td", { text: Number(r.last_close).toFixed(2) }),
      h("td", { text: Number(r.predicted_close).toFixed(2) }))));
  }

=======
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
  // ------------------------------------------------------------ watchlist
  async function refreshWatchlist() {
    watchlist = await api("/api/account/watchlist");
    renderWatchlist();
  }

  function renderWatchlist() {
    const bar = $("watchBar");
    bar.replaceChildren();
    if (watchlist.length) bar.append(h("span", { class: "muted", text: "Watchlist:" }));
    watchlist.forEach((t) => bar.append(h("button", {
      type: "button", class: "watch-chip", text: t,
      onclick: () => { $("ticker").value = t; predict(); },
    })));
    updateWatchButton();
  }

  function updateWatchButton() {
    const t = marketTicker($("ticker").value, $("market").value);
    const on = watchlist.includes(t);
    $("watchBtn").textContent = on ? "★ Watching" : "☆ Watch";
    $("watchBtn").setAttribute("aria-pressed", String(on));
  }

  async function toggleWatch() {
    const t = marketTicker($("ticker").value, $("market").value);
    if (!t) return;
    try {
      watchlist = watchlist.includes(t)
        ? await api(`/api/account/watchlist/${encodeURIComponent(t)}`, { method: "DELETE" })
        : await api("/api/account/watchlist", { method: "POST", body: { ticker: t } });
      renderWatchlist();
    } catch (e) {
      showNotice(e.message, "error");
    }
  }

  // ------------------------------------------------------------ predict
  async function predict() {
    const ticker = marketTicker($("ticker").value, $("market").value);
    if (!ticker) {
      showNotice("Enter a ticker symbol to analyze.", "error");
      return;
    }
    $("ticker").value = ticker;
    $("trainingTicker").textContent = ticker;
    updateWatchButton();
    const btn = $("predictBtn");
    btn.disabled = true;
    btn.textContent = "Loading...";
    showNotice("");
    try {
      const enc = encodeURIComponent(ticker);
      const [pred, metrics, hist] = await Promise.all([
        api(`/api/predict/${enc}`), api(`/api/metrics/${enc}`), api(`/api/history/${enc}?days=120`),
      ]);
      renderPrediction(pred, metrics);
      renderPriceChart(hist);
      renderBacktest(metrics);
      renderImportance(metrics);
      renderHeadlines(pred.headlines);
      $("cards").hidden = false;
      $("charts").hidden = false;
      $("researchNote").hidden = false;
      if (demoMode) showNotice("Demo mode: prices and headlines are synthetic. Results only prove the pipeline works.");
      else if (!pred.model.sentiment_used) {
        showNotice("This model uses real prices and technical indicators only. Recent headlines are shown but not used in its prediction.");
      }
    } catch (e) {
      $("cards").hidden = true;
      $("charts").hidden = true;
      $("researchNote").hidden = true;
<<<<<<< HEAD
      if (e.status === 402) return showLocked();
      if (/No trained model/.test(e.message)) {
        showNotice(`${e.message} Select "Train this stock" below.`);
        $("trainPanel").hidden = false;
=======
      const noModel = /No trained model/.test(e.message);
      if (noModel && user.is_admin) {
        showNotice(`${e.message} Use "Train SVM" above.`);
        $("trainPanel").hidden = false;
      } else if (noModel) {
        showNotice(`${e.message} Ask the site administrator to train a model for this ticker.`);
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
      } else {
        showNotice(e.message, "error");
      }
    } finally {
<<<<<<< HEAD
      btn.disabled = !$("locked").hidden;
      btn.textContent = "Predict";
=======
      btn.disabled = false;
      btn.textContent = "Analyze stock →";
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    }
  }

  function renderPrediction(p, m) {
    const up = p.direction === "UP";
    const d = $("direction");
    d.textContent = (up ? "UP " : "DOWN ") + (up ? "▲" : "▼");
    d.className = "big " + (up ? "up" : "down");
    $("asOf").textContent = "based on close of " + p.as_of;
    $("probBar").style.width = (p.prob_up * 100).toFixed(1) + "%";
    $("probText").textContent = `P(up) = ${(p.prob_up * 100).toFixed(1)}%   P(down) = ${((1 - p.prob_up) * 100).toFixed(1)}%`;
    $("lastClose").textContent = p.last_close.toFixed(2);
    $("nextClose").textContent = p.predicted_next_close.toFixed(2);
    $("expRet").textContent = fmtSigned(p.predicted_return_pct, 2) + "%";
    const forecastNotes = {
      validated: "The return model beat a no-change forecast during chronological validation.",
      baseline: "Return model did not beat the no-change baseline in validation; price forecast stays at the last close.",
      retrain: "This saved model predates baseline validation. Its price forecast stays at the last close; retrain it to check for a useful return signal.",
    };
    $("forecastNote").textContent = forecastNotes[p.model.return_forecast_status] || forecastNotes.retrain;

    const s = p.sentiment;
    const score = s.today !== 0 ? s.today : s.avg_7d;
    const sc = $("sentScore");
    sc.textContent = fmtSigned(score, 2);
    sc.className = "big " + (s.label === "positive" ? "up" : s.label === "negative" ? "down" : "flat");
    $("sentLabel").textContent = `${s.label} tone (scale -1 bearish to +1 bullish)`;
    $("sent7").textContent = fmtSigned(s.avg_7d, 2);
    $("sentCount").textContent = s.headline_count;

    const c = m.classifier;
    $("mAcc").textContent = fmtPct(c.accuracy);
    $("mBase").textContent = fmtPct(c.baseline_majority_accuracy);
    $("mPrice").textContent = fmtPct(m.price_only_classifier.accuracy);
    $("mAuc").textContent = c.roc_auc == null ? "n/a" : c.roc_auc.toFixed(3);
    $("mBrier").textContent = c.brier_score == null ? "n/a" : c.brier_score.toFixed(3);
    $("mMae").textContent = `${m.regressor.mae.toFixed(2)} vs ${m.regressor.naive_mae.toFixed(2)}`;
    $("mTrained").textContent = m.trained_at.replace("T", " ");
  }

  // ------------------------------------------------------------ charts
  function makeChart(key, canvasId, config) {
    if (charts[key]) charts[key].destroy();
    Chart.defaults.color = cssVar("--muted");
    Chart.defaults.borderColor = cssVar("--border");
    charts[key] = new Chart($(canvasId), config);
  }

  function renderPriceChart(hist) {
    makeChart("price", "priceChart", {
      type: "bar",
      data: {
        labels: hist.dates,
        datasets: [
          { type: "line", label: "Close", data: hist.close, yAxisID: "y", borderColor: cssVar("--accent"),
            pointRadius: 0, borderWidth: 2, tension: 0.15, order: 1 },
          { type: "bar", label: "Avg sentiment", data: hist.sentiment, yAxisID: "y2", order: 2,
            backgroundColor: hist.sentiment.map((v) => (v >= 0 ? cssVar("--up") : cssVar("--down")) + "99") },
        ],
      },
      options: {
        maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
        scales: {
          x: { ticks: { maxTicksLimit: 7 }, grid: { display: false } },
          y: { position: "left", title: { display: true, text: "Price" } },
          y2: { position: "right", min: -1, max: 1, grid: { display: false }, title: { display: true, text: "Sentiment" } },
        },
        plugins: { legend: { position: "bottom" } },
      },
    });
  }

  function renderBacktest(m) {
    const bt = m.backtest;
    makeChart("bt", "backtestChart", {
      type: "line",
      data: {
        labels: bt.map((r) => r.date),
        datasets: [
          { label: "Actual next close", data: bt.map((r) => r.actual_next_close), borderColor: cssVar("--muted"), pointRadius: 0, borderWidth: 2 },
          { label: "SVR predicted next close", data: bt.map((r) => r.predicted_next_close), borderColor: cssVar("--accent"), pointRadius: 0, borderWidth: 2, borderDash: [5, 3] },
        ],
      },
      options: {
        maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
        scales: { x: { ticks: { maxTicksLimit: 7 }, grid: { display: false } } },
        plugins: { legend: { position: "bottom" } },
      },
    });
    const b = m.backtest_summary;
    $("btSummary").textContent =
      `Last ${bt.length} test days shown. Long-or-cash strategy over the whole test period: ${fmtSigned(b.strategy_return_pct, 1)}% ` +
      `vs buy and hold ${fmtSigned(b.buy_hold_return_pct, 1)}% (no fees or slippage).`;
  }

  function renderImportance(m) {
    const items = m.feature_importance.slice(0, 10);
    makeChart("imp", "impChart", {
      type: "bar",
      data: {
        labels: items.map((i) => i.feature),
        datasets: [{
          label: "Importance", data: items.map((i) => i.importance),
          backgroundColor: items.map((i) => (i.group === "sentiment" ? cssVar("--accent") : cssVar("--neutral"))),
        }],
      },
      options: {
        indexAxis: "y", maintainAspectRatio: false,
        scales: { y: { grid: { display: false } } },
        plugins: {
          legend: { display: false },
          tooltip: { callbacks: { afterLabel: (ctx) => items[ctx.dataIndex].group + " feature" } },
        },
      },
    });
  }

  function renderHeadlines(list) {
    const ul = $("headlines");
    ul.replaceChildren();
    if (!list.length) {
      ul.append(h("li", { text: "No recent headlines were found for this ticker." }));
      return;
    }
    list.forEach((item) => ul.append(h("li", {},
      h("span", { class: "chip " + item.label, text: fmtSigned(item.score, 2) }),
      h("div", {}, h("div", { text: item.title }), h("time", { text: item.date })))));
  }

  // ------------------------------------------------------------ training (admin)
  async function train() {
    const ticker = marketTicker($("ticker").value, $("market").value);
    if (!ticker) {
      showNotice("Enter a ticker symbol before training.", "error");
      return;
    }
    $("ticker").value = ticker;
    $("trainingTicker").textContent = ticker;
    updateWatchButton();
    const btn = $("trainBtn"), log = $("trainLog");
    btn.disabled = true;
    btn.textContent = "Training... please wait";
    log.hidden = false;
    log.textContent = "Training started. This can take up to a minute.";
    showNotice("");
    try {
      const res = await api("/api/train", {
        method: "POST",
        body: { ticker, start: $("trainStart").value },
      });
      log.textContent = res.log.join("\n");
      await predict();
    } catch (e) {
<<<<<<< HEAD
      if (e.status === 402) return showLocked();
      log.textContent = "Training failed: " + e.message;
      showNotice(e.message, "error");
    } finally {
      btn.disabled = !$("locked").hidden;
      btn.textContent = "Train this stock";
=======
      log.textContent = "Training failed: " + e.message;
      showNotice(e.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Fetch data & train";
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    }
  }

  $("predictBtn").addEventListener("click", predict);
  $("ticker").addEventListener("keydown", (e) => { if (e.key === "Enter") predict(); });
  function updateTickerControls() {
    updateWatchButton();
    $("trainingTicker").textContent = marketTicker($("ticker").value, $("market").value) || "this ticker";
  }
  $("ticker").addEventListener("input", updateTickerControls);
  $("market").addEventListener("change", updateTickerControls);
  $("watchBtn").addEventListener("click", toggleWatch);
  $("trainToggle").addEventListener("click", () => { $("trainPanel").hidden = !$("trainPanel").hidden; });
  $("trainBtn").addEventListener("click", train);
  init();
})();
