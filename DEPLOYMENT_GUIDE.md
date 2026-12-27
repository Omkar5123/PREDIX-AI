# PREDIX-AI: Step-by-Step Guide (Payment Gateway → Deployment)

This guide matches the exact code in `backend/app.py`, `backend/billing.py`, `backend/create_plan.py`, `backend/create_admin.py`, `backend/security.py`, `backend/mailer.py`, and `Procfile`.

---

## Step 1: Prepare Razorpay Account (Test Mode First)

1. Go to [https://dashboard.razorpay.com/](https://dashboard.razorpay.com/) and create an account.
2. Complete **KYC verification** and **add your bank account** in Razorpay Settings (all settlements go directly from Razorpay to your bank — no bank details are stored in PREDIX-AI).
3. Request/confirm that **Subscriptions** and **UPI Autopay** are enabled on your Razorpay account.
4. Keep the dashboard switch on **Test Mode** while setting up and testing.

## Step 2: Generate Razorpay Test API Keys

1. In Razorpay Dashboard (**Test Mode**), open **Account & Settings → API Keys**.
2. Click **Generate Test Key**.
3. Save both values safely (never commit them to GitHub):
   - `RAZORPAY_KEY_ID` (starts with `rzp_test_...`)
   - `RAZORPAY_KEY_SECRET`

## Step 3: Create the ₹99/month Subscription Plan

From the `PREDIX-AI-main` project folder on your computer:

```bash
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
RAZORPAY_KEY_ID="rzp_test_..." RAZORPAY_KEY_SECRET="..." python backend/create_plan.py
```

**Windows (PowerShell):**
```powershell
$env:RAZORPAY_KEY_ID="rzp_test_..."
$env:RAZORPAY_KEY_SECRET="..."
python backend/create_plan.py
```

Copy the printed output:
```text
RAZORPAY_PLAN_ID=plan_XXXXXXXXXXXXXX
```

> Plans are separate for Test Mode and Live Mode. When you switch to Live Mode in Step 10, run `create_plan.py` again with your `rzp_live_...` keys.

## Step 4: Generate Production Secrets

Generate two strong random secrets locally:

```bash
python -c "import secrets; print('SECRET_KEY=' + secrets.token_urlsafe(48))"
python -c "import secrets; print('RAZORPAY_WEBHOOK_SECRET=' + secrets.token_urlsafe(32))"
```

Keep both saved safely. Production startup **fails** if `SECRET_KEY` is missing or shorter than 32 characters.

## Step 5: Deploy the Project on Railway

1. Push this updated `PREDIX-AI-main` folder to your GitHub repository.
2. Sign in to [https://railway.app/](https://railway.app/) and create a **New Project → Deploy from GitHub Repo**.
3. Select your repository. Railway automatically uses `Procfile`:
   ```text
   web: cd backend && gunicorn --workers 1 --threads 8 --timeout 180 --bind 0.0.0.0:$PORT app:app
   ```
   > Keep `--workers 1` when using SQLite to avoid write-locking conflicts.
4. Generate a public HTTPS domain in **Service → Settings → Networking → Generate Domain** (e.g., `https://your-app.up.railway.app`).

## Step 6: Add Persistent Storage (Volume) + Redis

Without a Volume, every redeploy wipes users, saved predictions, and paid subscriptions!

1. In your Railway project, click your web service → **Volumes → Add Volume**.
2. Set Mount Path to: `/data`
3. *(Recommended for production rate limiting)* In the Railway project, click **+ New → Database → Add Redis**. Copy its **private** `REDIS_URL`.

> If you already had users in an old ephemeral `instance/app.db`, export/back up that file and copy it to `/data/app.db` **before** switching `DATABASE_PATH`.

## Step 7: Configure Railway Environment Variables

In **Web Service → Variables**, add:

| Variable | Value | Required? |
|---|---|---|
| `PRODUCTION` | `1` | Yes |
| `SECRET_KEY` | 32+ char random secret from Step 4 | Yes |
| `BASE_URL` | `https://your-app.up.railway.app` (no trailing slash) | Yes |
| `DATABASE_PATH` | `/data/app.db` | Yes (with Volume) |
| `INSTANCE_DIR` | `/data/instance` | Yes (with Volume) |
| `MODELS_DIR` | `/data/models` | Yes (with Volume) |
| `RATELIMIT_STORAGE_URI` | Private Redis URL from Step 6 | Strongly recommended |
| `RAZORPAY_KEY_ID` | `rzp_test_...` (later `rzp_live_...`) | Yes (for billing) |
| `RAZORPAY_KEY_SECRET` | Key secret from Razorpay | Yes (for billing) |
| `RAZORPAY_PLAN_ID` | `plan_...` printed by `create_plan.py` | Yes (for billing) |
| `RAZORPAY_WEBHOOK_SECRET` | Random webhook secret from Step 4 | Yes (for billing) |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASSWORD` / `MAIL_FROM` | Your SMTP server (e.g. Brevo, Gmail App Password, Resend SMTP) | Optional (needed for password reset emails) |
| `NEWSAPI_KEY` | Your NewsAPI key | Optional |

Trigger a redeploy after adding variables, then verify `https://your-app.up.railway.app/api/health` returns `{"demo_mode": false, "status": "ok"}`.

## Step 8: Connect the Razorpay Webhook

1. In Razorpay Dashboard (**Test Mode**), go to **Account & Settings → Webhooks → + Add New Webhook**.
2. Set:
   - **Webhook URL:** `https://your-app.up.railway.app/api/billing/webhook`
   - **Secret:** exact same value as `RAZORPAY_WEBHOOK_SECRET` in Railway
   - **Active Events:** select all `subscription.*` events (`subscription.authenticated`, `subscription.activated`, `subscription.charged`, `subscription.pending`, `subscription.halted`, `subscription.cancelled`, `subscription.completed`, `subscription.paused`, `subscription.resumed`)
3. Save the webhook.

## Step 9: Create Your Admin Account & Test End-to-End

1. Public signup always creates normal users. Create or promote your admin account securely from a trusted Railway shell (with `/data` mounted):
   ```bash
   python backend/create_admin.py
   ```
   (Use a password of **12+ characters** with a letter and a number.)
2. Run a full **Test Mode** verification:
   - Register a normal user account → confirm 7-day free trial badge appears.
   - Open `/billing`, tick the consent box, click **Subscribe for ₹99/month**.
   - Complete payment using a Razorpay Test UPI / Test Card.
   - Confirm plan updates to **PREDIX-AI Pro**.
   - In Razorpay Dashboard → **Webhooks**, confirm delivery shows HTTP **200**.
   - Click **Cancel autopay** and confirm access remains active until the end of the paid period.
   - Confirm repeated wrong login attempts return HTTP **429**.
   - Confirm `/admin` opens for your admin user and is blocked for normal users.

## Step 10: Switch to Live Mode & Legal Checklist

1. Edit `frontend/pages/terms.html` — replace the placeholder contact line with your **business name, address, and support email**.
2. Check **SEBI compliance** in India: paid stock market prediction/recommendation services may require Research Analyst registration.
3. Switch Razorpay Dashboard to **Live Mode**:
   - Generate Live API keys (`rzp_live_...`).
   - Run `python backend/create_plan.py` with the Live keys to get your **Live** `RAZORPAY_PLAN_ID`.
   - Create the **Live** Webhook pointing to `https://your-app.up.railway.app/api/billing/webhook` with all `subscription.*` events.
   - Update `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_PLAN_ID`, and `RAZORPAY_WEBHOOK_SECRET` in Railway Variables.
4. Redeploy and verify with one real ₹99 subscription (you can issue a refund afterwards in the Razorpay Dashboard — note refunds do not automatically cancel access in the app).
5. Back up `/data/app.db` regularly!
