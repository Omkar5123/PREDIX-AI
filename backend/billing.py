"""
Free trial + PREDIX-AI Pro (Rs 99/month, auto-renewing through Razorpay Subscriptions).

  GET  /api/billing/status     trial / subscription state of the signed-in user
  POST /api/billing/subscribe  create (or reuse) a Razorpay subscription
  POST /api/billing/verify     verify the Checkout signature
  POST /api/billing/cancel     stop auto-renewal (access stays until the paid period ends)
  POST /api/billing/webhook    Razorpay -> server events (signature verified)

Security rules:
  * Price and plan are fixed on the server (RAZORPAY_PLAN_ID). The browser sends no amount.
  * Paid access is granted only from the subscription state fetched from Razorpay with the
    server's secret key, never from what the browser or a webhook body claims.
  * Card / UPI / bank details are entered on Razorpay's checkout and never reach this server.
  * Keys come from environment variables only.

Money goes to the bank account verified in your Razorpay dashboard (Razorpay settles it there).
"""
import hashlib
import hmac
import os
import time
from functools import wraps

import requests
from flask import Blueprint, current_app, jsonify, request

from auth import current_user, login_required
from db import get_db
from security import limiter

bp = Blueprint("billing", __name__, url_prefix="/api/billing")

API = "https://api.razorpay.com/v1"
PRICE_PAISE = 9900                 # Rs 99
TRIAL_DAYS = 7
GRACE_SECONDS = 24 * 3600          # covers a renewal charge that is still processing
TOTAL_CYCLES = 120                 # Razorpay needs a finite count: 120 months
RESYNC_SECONDS = 10 * 60
LIVE_STATUSES = ("authenticated", "active", "pending", "halted", "paused")


class GatewayError(Exception):
    pass


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def configured() -> bool:
    return all(_env(n) for n in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET",
                                 "RAZORPAY_PLAN_ID", "RAZORPAY_WEBHOOK_SECRET"))


def gateway(method: str, path: str, payload: dict | None = None) -> dict:
    try:
        res = requests.request(method, API + path, json=payload, timeout=20,
                               auth=(_env("RAZORPAY_KEY_ID"), _env("RAZORPAY_KEY_SECRET")))
        data = res.json()
    except (requests.RequestException, ValueError) as exc:
        raise GatewayError(str(exc)) from exc
    if res.status_code >= 400:
        raise GatewayError(str(data.get("error", {}).get("description", res.status_code)))
    return data


def _signature(secret: str, message: bytes) -> str:
    return hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def email_hash(email: str) -> str:
    return hashlib.sha256(email.strip().lower().encode()).hexdigest()


# ----------------------------------------------------------------- entitlement
def _row(user_id: int):
    return get_db().execute("SELECT * FROM subscriptions WHERE user_id = ?", (user_id,)).fetchone()


def sync_subscription(subscription_id: str) -> None:
    """Copy Razorpay's own record of a subscription into our database."""
    db = get_db()
    local = db.execute("SELECT * FROM subscriptions WHERE subscription_id = ?",
                       (subscription_id,)).fetchone()
    if local is None:
        return
    remote = gateway("GET", f"/subscriptions/{local['subscription_id']}")
    if remote.get("plan_id") != _env("RAZORPAY_PLAN_ID"):
        raise GatewayError("Subscription does not belong to the PREDIX-AI plan.")
    status = str(remote.get("status", ""))
    paid_until = local["paid_until"]
    # Extend access only when Razorpay says the subscription is in good standing AND money
    # has been collected. pending/halted (failed renewal) never extends it.
    if status in ("active", "completed", "cancelled") and int(remote.get("paid_count") or 0) > 0 \
            and remote.get("current_end"):
        paid_until = max(paid_until, float(remote["current_end"]))
    cancel = local["cancel_requested"] if status in LIVE_STATUSES + ("created",) else 0
    db.execute("UPDATE subscriptions SET status = ?, paid_until = ?, cancel_requested = ?, synced_at = ? "
               "WHERE user_id = ?", (status, paid_until, cancel, time.time(), local["user_id"]))
    db.commit()


def entitlement(user) -> dict:
    """Single source of truth for what a user may do."""
    now = time.time()
    sub = _row(user["id"])
    # If a renewal webhook was missed, ask Razorpay before locking a subscriber out.
    if sub and configured() and sub["status"] in LIVE_STATUSES + ("created",) \
            and sub["paid_until"] <= now and now - sub["synced_at"] > RESYNC_SECONDS:
        try:
            sync_subscription(sub["subscription_id"])
        except GatewayError as exc:
            current_app.logger.warning("subscription sync failed: %s", exc)
        sub = _row(user["id"])

    trial_ends = float(user["trial_ends_at"] or 0)
    paid_until = float(sub["paid_until"]) if sub else 0.0
    renewing = bool(sub and sub["status"] == "active" and not sub["cancel_requested"])
    pro = paid_until > 0 and now < paid_until + (GRACE_SECONDS if renewing else 0)

    if user["is_admin"]:
        plan = "admin"
    elif pro:
        plan = "pro"
    elif now < trial_ends:
        plan = "trial"
    else:
        plan = "expired"
    return {
        "plan": plan,
        "can_use": plan != "expired",
        "trial_ends_at": trial_ends,
        "trial_days_left": max(0, int((trial_ends - now + 86399) // 86400)),
        "paid_until": paid_until,
        "subscription_status": sub["status"] if sub else None,
        "cancel_requested": bool(sub and sub["cancel_requested"]),
        "price_rupees": PRICE_PAISE // 100,
        "payments_enabled": configured(),
    }


def access_required(fn):
    """Trial or paid users only (HTTP 402 once the trial is over)."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if user is None:
            return jsonify({"error": "Please sign in to continue."}), 401
        if not entitlement(user)["can_use"]:
            return jsonify({"error": "Your 7-day free trial has ended. Subscribe to PREDIX-AI Pro "
                                     f"(Rs {PRICE_PAISE // 100}/month) to train and predict.",
                            "code": "subscription_required"}), 402
        return fn(*args, **kwargs)
    return wrapper


def cancel_for_user(user_id: int, at_cycle_end: bool = True) -> None:
    """Cancel at Razorpay. Raises GatewayError if Razorpay could not be told."""
    sub = _row(user_id)
    if not sub or sub["status"] not in LIVE_STATUSES + ("created",):
        return
    remote = gateway("GET", f"/subscriptions/{sub['subscription_id']}")
    status = remote.get("status")
    if status in ("cancelled", "completed", "expired"):
        sync_subscription(sub["subscription_id"])
        return
    end_of_cycle = at_cycle_end and status == "active"
    gateway("POST", f"/subscriptions/{sub['subscription_id']}/cancel",
            {"cancel_at_cycle_end": 1 if end_of_cycle else 0})
    db = get_db()
    db.execute("UPDATE subscriptions SET cancel_requested = 1 WHERE user_id = ?", (user_id,))
    db.commit()
    sync_subscription(sub["subscription_id"])


# ----------------------------------------------------------------- endpoints
@bp.get("/status")
@login_required
def status():
    return jsonify(entitlement(current_user()))


@bp.post("/subscribe")
@login_required
@limiter.limit("10 per hour")
def subscribe():
    if not configured():
        return jsonify({"error": "Payments are not set up yet. Please try again later."}), 503
    user = current_user()
    if user["is_admin"]:
        return jsonify({"error": "The administrator account does not need a subscription."}), 409
    db = get_db()
    sub = _row(user["id"])
    try:
        if sub:
            sync_subscription(sub["subscription_id"])
            sub = _row(user["id"])
        if sub and sub["status"] in LIVE_STATUSES:
            return jsonify({"error": "You already have a subscription. To replace a failed one, "
                                     "cancel it first."}), 409
        if sub and sub["paid_until"] > time.time():
            return jsonify({"error": "Your current paid period is still running. "
                                     "You can subscribe again after it ends."}), 409
        if sub and sub["status"] == "created":
            subscription_id = sub["subscription_id"]     # reuse: never create duplicate mandates
        else:
            remote = gateway("POST", "/subscriptions", {
                "plan_id": _env("RAZORPAY_PLAN_ID"),
                "total_count": TOTAL_CYCLES,
                "quantity": 1,
                "customer_notify": 1,
                "notes": {"user_id": str(user["id"])},
            })
            subscription_id = remote["id"]
            db.execute(
                "INSERT INTO subscriptions (user_id, subscription_id, status, paid_until, cancel_requested, synced_at) "
                "VALUES (?, ?, 'created', 0, 0, ?) ON CONFLICT(user_id) DO UPDATE SET "
                "subscription_id = excluded.subscription_id, status = 'created', cancel_requested = 0, "
                "synced_at = excluded.synced_at", (user["id"], subscription_id, time.time()))
            db.commit()
    except GatewayError as exc:
        current_app.logger.error("subscribe failed: %s", exc)
        return jsonify({"error": "Could not reach the payment service. You have not been charged."}), 502
    return jsonify({"key_id": _env("RAZORPAY_KEY_ID"), "subscription_id": subscription_id,
                    "name": user["name"], "email": user["email"]})


@bp.post("/verify")
@login_required
def verify():
    data = request.get_json(silent=True) or {}
    payment_id = str(data.get("razorpay_payment_id", ""))
    signature = str(data.get("razorpay_signature", ""))
    sub = _row(current_user()["id"])
    if not configured() or not sub or not payment_id or not signature:
        return jsonify({"error": "Payment could not be verified."}), 400
    # Use the subscription id stored on the server, not one supplied by the browser.
    expected = _signature(_env("RAZORPAY_KEY_SECRET"),
                          f"{payment_id}|{sub['subscription_id']}".encode())
    if not hmac.compare_digest(expected, signature):
        return jsonify({"error": "Payment could not be verified."}), 400
    try:
        sync_subscription(sub["subscription_id"])
    except GatewayError as exc:
        current_app.logger.warning("post-payment sync failed: %s", exc)
    return jsonify(entitlement(current_user()))


@bp.post("/cancel")
@login_required
def cancel():
    try:
        cancel_for_user(current_user()["id"])
    except GatewayError as exc:
        current_app.logger.error("cancel failed: %s", exc)
        return jsonify({"error": "Could not cancel right now. Try again, or cancel the mandate in your UPI/bank app."}), 502
    return jsonify(entitlement(current_user()))


@bp.post("/webhook")
@limiter.exempt
def webhook():
    secret = _env("RAZORPAY_WEBHOOK_SECRET")
    raw = request.get_data()
    sent = request.headers.get("X-Razorpay-Signature", "")
    if not secret or not hmac.compare_digest(_signature(secret, raw).encode(), sent.encode()):
        return jsonify({"error": "bad signature"}), 400
    body = request.get_json(silent=True) or {}
    entity = ((body.get("payload") or {}).get("subscription") or {}).get("entity") or {}
    subscription_id = entity.get("id")
    if subscription_id:
        try:
            # Re-read from Razorpay: makes replays and out-of-order events harmless.
            sync_subscription(str(subscription_id))
        except GatewayError as exc:
            current_app.logger.error("webhook sync failed: %s", exc)
            return jsonify({"error": "retry later"}), 502   # Razorpay retries
    return jsonify({"ok": True})
