/* Subscription page. The browser never decides price or access; the server does. */
(async () => {
  const { $, api, message } = window.App;
  const user = await window.authReady;
  if (!user) return;
  const box = $("billMsg");
  const day = (s) => new Date(s * 1000).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });

  function render(b) {
    const live = ["active", "authenticated", "pending", "halted", "paused"].includes(b.subscription_status);
    const names = { admin: "Administrator", pro: "PREDIX-AI Pro", trial: "Free trial", expired: "Free trial ended" };
    $("planName").textContent = names[b.plan];
    let detail = "";
    if (b.plan === "admin") detail = "Full access. No subscription needed.";
    else if (b.plan === "trial") detail = `${b.trial_days_left} day(s) left, until ${day(b.trial_ends_at)}.`;
    else if (b.plan === "pro") detail = b.cancel_requested || !live
      ? `Autopay is off. Pro stays active until ${day(b.paid_until)}.`
      : `Paid until ${day(b.paid_until)}. ₹99 renews automatically.`;
    else detail = "Saved predictions stay viewable. Subscribe to make new ones.";
    if (["pending", "halted"].includes(b.subscription_status)) detail += " Your last renewal payment failed. Cancel below, then subscribe again.";
    $("planDetail").textContent = detail;
    const canBuy = (b.plan === "trial" || b.plan === "expired") && !live;
    $("offer").hidden = !canBuy;
    $("manage").hidden = !(live && !b.cancel_requested);
    if (canBuy && !b.payments_enabled) {
      $("subscribeBtn").disabled = true;
      message(box, "Payments are not switched on yet. Please check back soon.");
    }
  }

  const refresh = async () => { const b = await api("/api/billing/status"); render(b); return b; };

  async function waitForActivation() {
    for (let i = 0; i < 6; i++) {
      const b = await refresh();
      if (b.plan === "pro") return message(box, "Payment confirmed. Pro is active.", "ok");
      await new Promise((r) => setTimeout(r, 4000));
    }
    message(box, "Razorpay is still confirming your payment. Pro switches on automatically once it does; do not pay again.");
  }

  $("subscribeBtn").addEventListener("click", async () => {
    if (!$("consent").checked) return message(box, "Please tick the box to agree to automatic monthly payments.", "error");
    if (!window.Razorpay) return message(box, "The payment window could not load. Check your connection or ad blocker.", "error");
    const btn = $("subscribeBtn");
    btn.disabled = true;
    message(box, "");
    try {
      const s = await api("/api/billing/subscribe", { method: "POST", body: {} });
      const checkout = new window.Razorpay({
        key: s.key_id,
        subscription_id: s.subscription_id,
        name: "PREDIX-AI",
        description: "Pro, ₹99 per month",
        prefill: { name: s.name, email: s.email },
        theme: { color: "#ff6b35" },
        modal: { ondismiss: () => { btn.disabled = false; } },
        handler: async (response) => {
          try {
            await api("/api/billing/verify", { method: "POST", body: response });
            await waitForActivation();
          } catch (e) { message(box, e.message, "error"); }
          btn.disabled = false;
        },
      });
      checkout.on("payment.failed", () => message(box, "The payment did not go through. You can try again.", "error"));
      checkout.open();
    } catch (e) {
      message(box, e.message, "error");
      btn.disabled = false;
    }
  });

  $("cancelBtn").addEventListener("click", async () => {
    if (!confirm("Stop automatic monthly payments?")) return;
    try {
      render(await api("/api/billing/cancel", { method: "POST", body: {} }));
      message(box, "Autopay cancelled.", "ok");
    } catch (e) { message(box, e.message, "error"); }
  });

  refresh().catch((e) => message(box, e.message, "error"));
})();
