# Switching on payments

Do all of this with **Test Mode** keys first.

## 1. Keep your data (do this before deploying)
Subscriptions live in the database. Without a Railway Volume, a redeploy erases who has paid.

1. Add a Volume to the web service, mounted at `/data`.
2. Set `DATABASE_PATH=/data/app.db`, `INSTANCE_DIR=/data/instance`, `MODELS_DIR=/data/models`.
3. If your live site already has users, copy its database to `/data/app.db` before switching.

## 2. Razorpay
1. Create a Razorpay account and complete KYC. **Add your bank account there**; Razorpay settles
   payments to it. No bank details go into this code.
2. Ask Razorpay to enable Subscriptions and UPI Autopay if they are not already on.
3. Account & Settings > API Keys: generate a key id and secret.
4. Create the plan (on your computer, in the project folder, after `pip install -r requirements.txt`):
   macOS/Linux: `RAZORPAY_KEY_ID=... RAZORPAY_KEY_SECRET=... python backend/create_plan.py`
   PowerShell: `$env:RAZORPAY_KEY_ID="..."; $env:RAZORPAY_KEY_SECRET="..."; python backend/create_plan.py`
5. Webhooks > Add: URL `https://YOUR-DOMAIN/api/billing/webhook`, a long random secret, and all
   `subscription.*` events.

## 3. Railway Variables
| Variable | Value |
|---|---|
| `RAZORPAY_KEY_ID` | key id |
| `RAZORPAY_KEY_SECRET` | key secret |
| `RAZORPAY_PLAN_ID` | printed by create_plan.py |
| `RAZORPAY_WEBHOOK_SECRET` | the webhook secret you chose |
| `PRODUCTION` | `1` |
| `SECRET_KEY` | 32+ random characters |

Never commit these or paste them into chats.

## 4. Test before going live
- Register, open Subscription, pay with a Razorpay test method.
- Check the plan shows Pro and the webhook shows delivered (200) in Razorpay.
- Cancel autopay and confirm access stays until the paid date.

Then repeat the plan and webhook steps with live keys.

## 5. Before taking real money
- Fill in your business name, address and support email on `/terms` (frontend/pages/terms.html).
- Check SEBI rules: paid stock predictions in India may need Research Analyst registration.
- Refunds and disputes are handled in the Razorpay dashboard. A refund does not end access by itself.

## How the trial works
7 days from sign-up (existing accounts: 7 days from this update). Afterwards saved predictions stay
viewable; training, predictions and charts need Pro. One trial per email address. Email addresses are
not verified, so someone can get another trial with a new address.
