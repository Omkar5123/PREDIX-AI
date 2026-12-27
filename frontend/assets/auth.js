/* Login, register, forgot-password and reset-password forms. */
(() => {
  const { $, api, message, safeNext } = window.App;

  function togglePasswords() {
    document.querySelectorAll(".pw-wrap").forEach((wrap) => {
      const input = wrap.querySelector("input");
      const btn = wrap.querySelector("button");
      if (!input || !btn) return;
      btn.addEventListener("click", () => {
        const show = input.type === "password";
        input.type = show ? "text" : "password";
        btn.textContent = show ? "Hide" : "Show";
        btn.setAttribute("aria-pressed", String(show));
      });
    });
  }

  function strength(pw) {
    let s = 0;
    if (pw.length >= 8) s++;
    if (pw.length >= 12) s++;
    if (/[A-Za-z]/.test(pw) && /\d/.test(pw)) s++;
    if (/[^A-Za-z0-9]/.test(pw)) s++;
    return s; // 0..4
  }

  function passwordProblem(pw) {
    if (pw.length < 12) return "Password must be at least 12 characters.";
    if (!/[A-Za-z]/.test(pw) || !/\d/.test(pw)) return "Password must contain at least one letter and one number.";
    return null;
  }

  function wireStrength(inputId) {
    const input = $(inputId), bar = $("strengthBar");
    if (!input || !bar) return;
    input.addEventListener("input", () => {
      const s = strength(input.value);
      bar.style.width = (s * 25) + "%";
      bar.style.background = s <= 1 ? "var(--down)" : s === 2 ? "var(--accent)" : "var(--up)";
    });
  }

  async function submit(form, btn, errBox, action) {
    message(errBox, "");
    const label = btn.textContent;
    btn.disabled = true;
    btn.textContent = "Please wait...";
    try {
      await action();
    } catch (e) {
      message(errBox, e.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = label;
    }
  }

  function afterAuth() {
    location.href = safeNext() || "/dashboard";
  }

  // ----- login
  const loginForm = $("loginForm");
  if (loginForm) {
    loginForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      submit(loginForm, $("submitBtn"), $("formMsg"), async () => {
        await api("/api/auth/login", {
          method: "POST", noRedirect: true,
          body: { email: $("email").value, password: $("password").value, remember: $("remember").checked },
        });
        afterAuth();
      });
    });
  }

  // ----- register
  const registerForm = $("registerForm");
  if (registerForm) {
    wireStrength("password");
    registerForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      submit(registerForm, $("submitBtn"), $("formMsg"), async () => {
        const pw = $("password").value;
        const problem = passwordProblem(pw);
        if (problem) throw new Error(problem);
        if (pw !== $("confirm").value) throw new Error("Passwords do not match.");
        if (!$("terms").checked) throw new Error("Please confirm you understand this is not financial advice.");
        await api("/api/auth/register", {
          method: "POST", noRedirect: true,
          body: { name: $("name").value, email: $("email").value, password: pw },
        });
        afterAuth();
      });
    });
  }

  // ----- forgot
  const forgotForm = $("forgotForm");
  if (forgotForm) {
    forgotForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      submit(forgotForm, $("submitBtn"), $("formMsg"), async () => {
        const res = await api("/api/auth/forgot", { method: "POST", noRedirect: true, body: { email: $("email").value } });
        message($("formMsg"), res.message, "ok");
        forgotForm.reset();
      });
    });
  }

  // ----- reset
  const resetForm = $("resetForm");
  if (resetForm) {
    wireStrength("password");
    const token = new URLSearchParams(location.search).get("token");
    if (!token) message($("formMsg"), "This reset link is missing its token. Request a new link.", "error");
    resetForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      submit(resetForm, $("submitBtn"), $("formMsg"), async () => {
        if (!token) throw new Error("This reset link is missing its token.");
        const pw = $("password").value;
        const problem = passwordProblem(pw);
        if (problem) throw new Error(problem);
        if (pw !== $("confirm").value) throw new Error("Passwords do not match.");
        const res = await api("/api/auth/reset", { method: "POST", noRedirect: true, body: { token, password: pw } });
        message($("formMsg"), res.message + " Redirecting to sign in...", "ok");
        setTimeout(() => { location.href = "/login"; }, 1500);
      });
    });
  }

  togglePasswords();
})();
