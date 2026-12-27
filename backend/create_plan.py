"""Create the Rs 99/month Razorpay plan once, then put the printed id in RAZORPAY_PLAN_ID.

    RAZORPAY_KEY_ID=... RAZORPAY_KEY_SECRET=... python backend/create_plan.py

Run it once with test keys and once with live keys (plans are separate per mode).
"""
from billing import PRICE_PAISE, GatewayError, gateway

if __name__ == "__main__":
    try:
        plan = gateway("POST", "/plans", {
            "period": "monthly", "interval": 1,
            "item": {"name": "PREDIX-AI Pro", "amount": PRICE_PAISE, "currency": "INR"},
        })
    except GatewayError as exc:
        raise SystemExit(f"Could not create the plan: {exc}")
    print("RAZORPAY_PLAN_ID=" + plan["id"])
