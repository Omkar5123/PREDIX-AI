/* Profile page: details, edit profile, change password, watchlist, history, delete account. */
(async () => {
  const { $, h, api, message, logout } = window.App;
  let user = await window.authReady;
  if (!user) return;

  const fmtDate = (s) => (s ? new Date(s.replace(" ", "T") + "Z").toLocaleString() : "Never");

  function renderUser() {
    $("avatar").textContent = (user.name || "?").trim().charAt(0).toUpperCase();
    $("pName").textContent = user.name;
    $("pEmail").textContent = user.email;
    $("pRole").hidden = !user.is_admin;
    $("pSince").textContent = fmtDate(user.created_at).split(",")[0];
    $("pLast").textContent = fmtDate(user.last_login);
    $("fName").value = user.name;
    $("fEmail").value = user.email;
    $("fBio").value = user.bio || "";
    $("bioCount").textContent = $("fBio").value.length;
    window.App.renderNav(user);
  }

  async function guarded(btn, box, fn) {
    message(box, "");
    const label = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Please wait...";
    try { await fn(); } catch (e) { message(box, e.message, "error"); } finally { btn.disabled = false; btn.textContent = label; }
  }

  // ---------------------------------------------------- edit profile
  $("fBio").addEventListener("input", () => { $("bioCount").textContent = $("fBio").value.length; });
  $("profileForm").addEventListener("submit", (ev) => {
    ev.preventDefault();
    guarded($("profileBtn"), $("profileMsg"), async () => {
      const res = await api("/api/account/profile", { method: "PATCH", body: { name: $("fName").value, bio: $("fBio").value } });
      user = res.user;
      renderUser();
      message($("profileMsg"), "Profile saved.", "ok");
    });
  });

  // ---------------------------------------------------- change password
  $("passwordForm").addEventListener("submit", (ev) => {
    ev.preventDefault();
    guarded($("passwordBtn"), $("passwordMsg"), async () => {
      if ($("newPw").value !== $("newPw2").value) throw new Error("New passwords do not match.");
      const res = await api("/api/account/password", {
        method: "POST", body: { current_password: $("curPw").value, new_password: $("newPw").value },
      });
      $("passwordForm").reset();
      message($("passwordMsg"), res.message, "ok");
    });
  });

  // ---------------------------------------------------- watchlist
  async function loadWatchlist() {
    const list = await api("/api/account/watchlist");
    const box = $("watchlist");
    box.replaceChildren();
    $("watchEmpty").hidden = list.length > 0;
    list.forEach((t) => box.append(h("span", { class: "chip-btn" },
      h("a", { href: "/dashboard", text: t, title: "Open on dashboard" }),
      h("button", {
        type: "button", "aria-label": "Remove " + t, text: "×",
        onclick: async () => { await api(`/api/account/watchlist/${encodeURIComponent(t)}`, { method: "DELETE" }); loadWatchlist(); },
      }))));
  }

  // ---------------------------------------------------- history
  async function loadHistory() {
    const rows = await api("/api/account/predictions?limit=25");
    const body = $("historyBody");
    body.replaceChildren();
    $("historyEmpty").hidden = rows.length > 0;
    $("clearHistory").hidden = rows.length === 0;
    $("pCount").textContent = rows.length >= 25 ? "25+ (latest shown)" : String(rows.length);
    rows.forEach((r) => body.append(h("tr", {},
      h("td", { text: fmtDate(r.created_at) }),
      h("td", { text: r.ticker }),
      h("td", { text: r.as_of || "" }),
      h("td", { class: r.direction === "UP" ? "up" : "down", text: r.direction }),
      h("td", { text: (r.prob_up * 100).toFixed(1) + "%" }),
      h("td", { text: Number(r.last_close).toFixed(2) }),
      h("td", { text: Number(r.predicted_close).toFixed(2) }))));
  }

  $("clearHistory").addEventListener("click", async () => {
    if (!confirm("Clear your prediction history?")) return;
    await api("/api/account/predictions", { method: "DELETE" });
    loadHistory();
  });

  // ---------------------------------------------------- logout + delete
  $("logoutBtn").addEventListener("click", logout);
  $("deleteForm").addEventListener("submit", (ev) => {
    ev.preventDefault();
<<<<<<< HEAD
    if (!confirm("This permanently deletes your account and cancels any autopay. Continue?")) return;
=======
    if (!confirm("This permanently deletes your account. Continue?")) return;
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    guarded($("deleteBtn"), $("deleteMsg"), async () => {
      await api("/api/account", { method: "DELETE", body: { password: $("delPw").value } });
      location.href = "/";
    });
  });

  renderUser();
  loadWatchlist();
  loadHistory();
})();
