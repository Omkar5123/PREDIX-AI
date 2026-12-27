/* Shared helpers: API client (CSRF + 401 handling), session bootstrap, navbar, 3D card tilt. */
(() => {
  let csrf = null;

  const $ = (id) => document.getElementById(id);

  function h(tag, attrs, ...children) {
    const el = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([k, v]) => {
      if (v === false || v == null) return;
      if (k === "class") el.className = v;
      else if (k === "text") el.textContent = v;
      else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? "" : v);
    });
    children.flat().forEach((c) => c != null && el.append(c.nodeType ? c : document.createTextNode(String(c))));
    return el;
  }

  async function readJson(res) {
    try { return await res.json(); } catch (_) { return null; }
  }

  async function ensureCsrf() {
    if (!csrf) {
      const res = await fetch("/api/auth/csrf", { credentials: "same-origin" });
      const data = await readJson(res);
      csrf = data && data.csrf;
    }
    return csrf;
  }

  function safeNext() {
    const n = new URLSearchParams(location.search).get("next");
    return n && n.startsWith("/") && !n.startsWith("//") && !n.startsWith("/\\") ? n : null;
  }

  function marketTicker(value, market) {
    const ticker = value.trim().toUpperCase();
    if (!ticker) return "";
    const symbol = ticker.replace(/\.(NS|BO)$/, "");
    if (market === "NSE") return symbol + ".NS";
    if (market === "BSE") return symbol + ".BO";
    return ticker;
  }

  function goLogin() {
    location.href = "/login?next=" + encodeURIComponent(location.pathname);
  }

  /** fetch wrapper: JSON bodies, CSRF header on writes, redirect to /login on 401. */
  async function api(path, opts = {}) {
    const method = (opts.method || "GET").toUpperCase();
    const headers = Object.assign({}, opts.headers || {});
    let body = opts.body;
    if (body !== undefined && !(body instanceof FormData) && typeof body !== "string") {
      body = JSON.stringify(body);
      headers["Content-Type"] = "application/json";
    }
    if (method !== "GET") headers["X-CSRF-Token"] = await ensureCsrf();

    const res = await fetch(path, { method, headers, body, credentials: "same-origin" });
    const data = await readJson(res);
    if (data && data.csrf) csrf = data.csrf;
    if (!res.ok) {
      if (res.status === 401 && !opts.noRedirect && !document.body.hasAttribute("data-guest-only")) goLogin();
      if (res.status === 403 && data && /CSRF/.test(data.error || "")) csrf = null;
      const err = new Error((data && data.error) || `Request failed (${res.status})`);
      err.status = res.status;
      throw err;
    }
    return data;
  }

  function message(el, text, kind) {
    if (!el) return;
    el.textContent = text || "";
    el.className = "msg" + (kind ? " " + kind : "");
    el.hidden = !text;
  }

  async function logout() {
    try { await api("/api/auth/logout", { method: "POST", noRedirect: true }); } catch (_) { /* ignore */ }
    location.href = "/";
  }

  function renderNav(user) {
    const nav = $("siteNav");
    if (!nav) return;
    nav.replaceChildren();
    const path = location.pathname;
    const link = (href, label) => h("a", { href, text: label, "aria-current": path === href ? "page" : false });

    const inner = h("div", { class: "nav-inner" });
    inner.append(
      h("a", { class: "brand", href: "/", "aria-label": "PREDIX-AI home" },
        h("span", { class: "brand-mark-wrap" },
          h("img", { class: "brand-mark", src: "/assets/predix-logo-mark.png", alt: "PREDIX-AI emblem", width: 36, height: 36 })),
        h("span", { class: "brand-text" },
          "PREDIX",
          h("span", { class: "brand-dash", text: "-" }),
          h("span", { class: "brand-ai", text: "AI" }))),
    );
    if (user) {
      const links = [link("/dashboard", "Dashboard")];
      if (user.is_admin) links.push(link("/admin", "Admin"));
      links.push(link("/billing", "Subscription"), link("/profile", "Profile"));
      inner.append(h("nav", { class: "nav-links", "aria-label": "Main" }, links));
    } else {
      inner.append(h("div", { class: "nav-links" }));
    }

    const right = h("div", { class: "nav-right" });
    if (user) {
      const initial = (user.name || "?").trim().charAt(0).toUpperCase();
      right.append(
        h("details", { class: "user-menu" },
          h("summary", { "aria-label": "Account menu" }, h("span", { class: "avatar", text: initial }), h("span", { class: "user-name", text: user.name })),
          h("div", { class: "menu" },
            h("div", { class: "who", text: user.email }),
            h("a", { href: "/profile", text: "My profile" }),
            h("a", { href: "/dashboard", text: "Dashboard" }),
            h("a", { href: "/billing", text: "Subscription" }),
            h("button", { type: "button", text: "Log out", onclick: logout }))),
      );
    } else {
      right.append(h("a", { class: "btn", href: "/login", text: "Log in" }), h("a", { class: "btn primary", href: "/register", text: "Sign up" }));
    }
    inner.append(right);
    nav.append(inner);
  }

  function wire3DTilt() {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    document.querySelectorAll(".tilt-3d").forEach((card) => {
      if (card.dataset.tiltWired) return;
      card.dataset.tiltWired = "1";
      card.addEventListener("pointermove", (e) => {
        const r = card.getBoundingClientRect();
        const px = (e.clientX - r.left) / r.width;
        const py = (e.clientY - r.top) / r.height;
        card.style.setProperty("--ry", `${(px - 0.5) * 9}deg`);
        card.style.setProperty("--rx", `${-(py - 0.5) * 9}deg`);
        card.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
        card.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
      });
      card.addEventListener("pointerleave", () => {
        card.style.setProperty("--rx", "0deg");
        card.style.setProperty("--ry", "0deg");
      });
    });
  }

  async function showPlanBadge() {
    try {
      const b = await api("/api/billing/status", { noRedirect: true });
      const text = { pro: "Pro", trial: `Trial: ${b.trial_days_left}d left`, expired: "Trial ended" }[b.plan];
      const right = document.querySelector(".nav-right");
      if (text && right && !right.querySelector(".badge")) {
        right.prepend(h("a", { href: "/billing", class: "badge " + (b.plan === "pro" ? "live" : "warn"), text }));
      }
    } catch (_) { /* the badge is optional */ }
  }

  async function bootstrap() {
    wire3DTilt();
    let user = null;
    try {
      const data = await api("/api/auth/me", { noRedirect: true });
      user = data.user;
    } catch (_) { /* backend unreachable: treat as signed out */ }
    window.currentUser = user;
    renderNav(user);
    if (user) showPlanBadge();
    document.querySelectorAll("[data-auth='in']").forEach((e) => { e.hidden = !user; });
    document.querySelectorAll("[data-auth='out']").forEach((e) => { e.hidden = !!user; });
    document.querySelectorAll("[data-admin-only]").forEach((e) => { e.hidden = !(user && user.is_admin); });
    if (document.body.hasAttribute("data-require-auth") && !user) { goLogin(); return null; }
    if (document.body.hasAttribute("data-guest-only") && user) { location.replace(safeNext() || "/dashboard"); return user; }
    return user;
  }

  window.App = { $, h, api, message, logout, safeNext, renderNav, marketTicker, wire3DTilt };
  window.authReady = bootstrap();
})();
