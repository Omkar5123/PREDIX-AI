<<<<<<< HEAD
# PREDIX-AI
=======
# Stock Sentiment SVM - full website
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed

A complete web app that predicts the **next trading day's direction (UP/DOWN) and closing price** with Support
Vector Machines trained on automatically downloaded Yahoo Finance price history. The dashboard also shows recent
financial-news sentiment alongside the model results.

**Website features:** landing page, register, login, logout, "keep me signed in", forgot/reset password,
dashboard (predictions + charts), dedicated administrator page (/admin) for model training and news uploads,
profile page (edit details, change password, watchlist, prediction history, delete account).

```
<<<<<<< HEAD
predix-ai/
=======
stock-sentiment-svm/
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
├── backend/
│   ├── app.py              Flask app: pages, API, sessions, CSRF, security headers
│   ├── auth.py             register / login / logout / reset / profile / watchlist / history API
│   ├── db.py               SQLite schema + helpers (standard library only)
│   ├── mailer.py           password-reset email (prints to console if SMTP is not configured)
│   ├── data_collection.py  prices (yfinance), historical news CSV loader, live news fetchers
│   ├── sentiment.py        VADER (+ finance lexicon) or FinBERT scoring
│   ├── features.py         technical + sentiment features, targets
│   ├── train.py            SVC + SVR training, tuning, evaluation, saving
│   ├── predict.py          inference + chart data
│   └── demo_data.py        synthetic data for offline testing
├── frontend/
│   ├── pages/              index, login, register, forgot, reset, dashboard, profile, 404 (.html)
│   └── assets/             style.css, common.js, auth.js, dashboard.js, profile.js
├── data/                   optional local news data for command-line training
├── models/                 trained .joblib bundles + metrics JSON
├── instance/               created at runtime: app.db (SQLite) and secret_key  (git-ignored)
└── requirements.txt
```

<<<<<<< HEAD
**Subscriptions:** 7-day free trial, then Rs 99/month with Razorpay autopay. Setup is in [PAYMENTS_SETUP.md](PAYMENTS_SETUP.md).

=======
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
## 1. Setup

```bash
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Run it (demo data, no internet or dataset needed)

```bash
cd backend
DEMO_MODE=1 python app.py           # Windows PowerShell: $env:DEMO_MODE=1; python app.py
```

1. Open http://127.0.0.1:5000 and click **Create free account**.
<<<<<<< HEAD
2. Create the administrator with `python backend/create_admin.py`. Members can train and predict during their 7-day trial and with Pro.
3. Train a stock from the dashboard, then predict. Models are shared between users.
=======
2. **The first account you register becomes the administrator.** Only the admin can train models.
3. Open **Admin** from the navigation to train a model. Then use the dashboard to make predictions. Every other user can then see predictions for trained tickers.
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
   Admin also has a background action to train the current NSE EQ listed-stock universe, with progress, failed symbols, retry, and resume controls. Run the server without demo mode first. This can take hours; BSE-only listings are not part of the NSE symbol list, though you can train an individual BSE ticker if Yahoo Finance has its `.BO` history.

Demo data is **synthetic**; it only proves the pipeline works.

## 3. Deploy

The repository includes a `Procfile` for Linux hosting platforms that support
Procfile web processes. Add a persistent disk and set these environment variables
to keep accounts, sessions, models and bulk-training progress after a restart:

| Variable | Example | Purpose |
|---|---|---|
| `INSTANCE_DIR` | `/var/data/instance` | SQLite database, session secret and training progress |
| `MODELS_DIR` | `/var/data/models` | Trained model bundles and evaluation metrics |
| `SECRET_KEY` | generated random secret | Signs session cookies; do not use the development default |
| `PRODUCTION` | `1` | Enables secure session cookies (requires HTTPS) |
| `BASE_URL` | `https://your-domain.example` | Public URL used in password-reset links |
| `PORT` | supplied by host | Public application port (set by most platforms) |

Deploy with the repository root as the service root and install from
`requirements.txt`. Configure SMTP variables before enabling password resets.
<<<<<<< HEAD
Create the administrator with `backend/create_admin.py`. Keep the single Gunicorn worker: the training lock and some
=======
The first account registered is the administrator, so register it immediately
after deployment. Keep the single Gunicorn worker: the training lock and some
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
rate limits are process-local. This setup is suitable for a student project;
for a public multi-instance service, move account data and rate limiting to
shared services and add operational monitoring.

## 4. Use real data

**Prices are fetched automatically** from Yahoo Finance. In the dashboard and Admin page, select **India - NSE** or
**India - BSE** and enter the exchange symbol (for example `RELIANCE`); the app maps it to Yahoo's `.NS` or `.BO`
symbol. Price history uses Yahoo's regular `Close` and OHLC values rather than dividend-adjusted `Adj Close` values.
A company must have a quote available from Yahoo Finance for that exchange. Historical headlines are optional. Free
news APIs generally provide only recent days or weeks, not enough ticker-specific history for a multi-year model.
Training from the dashboard or Admin page automatically downloads historical prices from Yahoo Finance; no price
history CSV or model picker is needed. By default, the model uses real prices and technical indicators only. Live
headlines still appear on the dashboard but are not used by that price-only model. Historical news can optionally be
provided for command-line training as described below.
After changing to regular closes, retrain existing real-data models before using them so their training and prediction
features use the same price basis.
Models trained with synthetic demo prices are not listed or usable when the app is running with Yahoo Finance data.
Retrain each ticker from the Admin page (with demo mode off) before using its predictions; this replaces that ticker's
saved model with one trained on Yahoo Finance prices.
If a historical news CSV is supplied, two layouts are auto-detected:

| Layout | Columns | Notes |
|---|---|---|
| Long | `date`, `headline` (or `title`/`text`), optional `ticker`/`stock`/`symbol` | one headline per row; if a ticker column exists only the chosen ticker is used |
| Wide | `Date`, `Top1` ... `Top25` | Kaggle "Daily News for Stock Market Prediction" style (market-wide news; train against an index such as `^DJI`) |

Search Kaggle for "stock market news headlines" or "financial news headlines". Check each dataset's licence and
date range, and use the same date range for prices.

**Train** from the Admin page or dashboard without a file, or from the command line with optional historical news:

```bash
cd backend
python train.py --ticker AAPL --start 2019-01-01
python train.py --ticker RELIANCE.NS --start 2019-01-01
```

To include historical headline sentiment from a local dataset, add `--news-csv ../data/news.csv`.
Use **Check price history** on the Admin page to confirm the ticker, source, and date range returned before training.

**Run without `DEMO_MODE`** for real prices (yfinance) and live headlines (Yahoo Finance + Google News RSS;
optionally set `NEWSAPI_KEY`).

To switch from demo mode to real prices in PowerShell, stop the running server with **Ctrl+C**, then run:

```powershell
Remove-Item Env:DEMO_MODE -ErrorAction SilentlyContinue
python app.py
```

Models trained in demo mode use synthetic prices and cannot be used with real prices. After switching modes,
train the ticker again from the Admin page to create a model from automatically downloaded real prices.

## 5. Accounts and security

| Area | What is implemented |
|---|---|
| Passwords | hashed with werkzeug (scrypt); minimum 8 chars with a letter and a number; never returned by the API |
| Sessions | signed HttpOnly cookie, `SameSite=Lax`; "keep me signed in" = 14 days, otherwise a browser-session cookie; session rotated on login/register |
| CSRF | every POST/PATCH/DELETE under `/api/` needs the `X-CSRF-Token` header (the frontend handles this) |
| Brute force | 5 failed logins per email+IP, then 15-minute lock; forgot-password requests are rate-limited too |
| Enumeration | login and forgot-password give identical responses for unknown emails |
| Reset links | signed, expire after 1 hour, single use (invalid once the password changes) |
| Browser hardening | Content-Security-Policy (scripts only from this site and cdnjs.cloudflare.com), `X-Frame-Options: DENY`, `nosniff`, no-store caching on API and pages |
<<<<<<< HEAD
| Authorisation | prediction/data endpoints need login; training and prediction need a trial or Pro; bulk training and model deletion need admin; users only ever see their own watchlist and history |
=======
| Authorisation | prediction/data endpoints need login; model training needs admin; users only ever see their own watchlist and history |
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
| Account deletion | requires the password; deletes the user, watchlist and history |

### Environment variables

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | session signing key. If unset, a random key is generated once in `instance/secret_key` |
| `PRODUCTION=1` | marks the session cookie `Secure` (use only behind HTTPS) |
| `BASE_URL` | public site URL used in reset emails, e.g. `https://example.com` (recommended in production) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `MAIL_FROM` | send real password-reset emails. **Without `SMTP_HOST` the reset link is printed in the server console**, which is how it works in local development |
| `DEMO_MODE=1` | synthetic prices and headlines |
| `NEWSAPI_KEY` | optional extra live-news source |
| `PORT` | default 5000 |

### Enable password-reset emails

The forgot-password form emails a signed, single-use link that expires after
one hour. To deliver it to an inbox, configure SMTP before starting the Flask
server. For Gmail, use `smtp.gmail.com` on port `587`, your full Gmail address
as `SMTP_USER`, and a Google **App Password** as `SMTP_PASSWORD` (not your
regular account password). Set `MAIL_FROM` to an address permitted by your
SMTP provider and `BASE_URL` to the public URL where this app is hosted.

For local PowerShell testing, set these in the same terminal before launching
the app; replace the example values and do not commit credentials:

```powershell
$env:SMTP_HOST = "smtp.gmail.com"
$env:SMTP_PORT = "587"
$env:SMTP_USER = "your-address@gmail.com"
$env:SMTP_PASSWORD = "your-google-app-password"
$env:MAIL_FROM = "your-address@gmail.com"
$env:BASE_URL = "http://127.0.0.1:5000"
python backend\app.py
```

Port `465` uses SMTP SSL automatically. For providers that use SSL explicitly,
you can also set `$env:SMTP_USE_SSL = "1"`.

To test the SMTP settings without requesting a password-reset link:

```powershell
python backend\mailer.py --to "recipient@example.com"
```

For deployment, add the same SMTP variables and the production `BASE_URL` to
your hosting provider's environment settings, then restart/redeploy the app.
When `SMTP_HOST` is not set, local development prints the reset link to the
server console instead of sending email. The API intentionally returns the
same confirmation for existing and unknown email addresses.

## 6. Pages

| URL | Access |
|---|---|
| `/` | public landing page |
| `/register`, `/login`, `/forgot`, `/reset?token=...` | guests (signed-in users are sent to the dashboard) |
| `/dashboard` | signed-in users: predictions, charts, watchlist (+ model training for admin) |
| `/profile` | signed-in users: account details, edit profile, change password, watchlist, history, delete account |
| `/admin` | administrators: train models, review saved models, delete individual or all trained models |

## 7. API

Account endpoints are documented at the top of `backend/auth.py`. Model endpoints:

| Method | Endpoint | Access |
|---|---|---|
| GET | `/api/health` | public |
| GET | `/api/models`, `/api/metrics/<ticker>` | login |
| GET | `/api/predict/<ticker>` (also saves to your history) | login |
| GET | `/api/history/<ticker>?days=120` | login |
<<<<<<< HEAD
| POST | `/api/train` | trial or Pro |
=======
| POST | `/api/train` | admin |
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
| DELETE | `/api/admin/models/<ticker>`, `/api/admin/models` | admin; delete one model or all saved models |

## 8. How the model is built

1. **Prices**: daily OHLCV from `yfinance`.
2. **Headlines** scored to [-1, 1] with VADER (extended with finance words) or FinBERT.
3. **Sentiment features**: daily mean/max/min/std/count, 3- and 7-day rolling means, change vs 7-day average.
   Weekend news is attached to the next trading day.
4. **Technical features**: 1/2/5/10-day returns, SMA ratio, price vs 20-day SMA, volatility, RSI(14), MACD histogram,
   volume change, high-low range.
5. **Targets** (shifted so day *t* predicts *t+1*): direction and next-day return.
6. **Split**: chronological 80/20 with a one-day gap, never shuffled.
7. **Tuning**: `GridSearchCV` + chronological `TimeSeriesSplit` over kernel, C, gamma; scaler inside a `Pipeline`.
   When historical sentiment exists, price-only and price-plus-sentiment models are compared using training-period
   cross-validation; sentiment is used only when its improvement exceeds one standard error.
8. **Models**: `SVC` (Platt-calibrated probabilities using expanding chronological folds) for direction, `SVR` for return -> price.
   The return model is used only when its chronological validation MAE beats a zero-return forecast by more than
   one standard error; otherwise the app reports an unchanged-close estimate rather than inventing a precise price move.
9. **Evaluation on the held-out period**: accuracy, balanced accuracy, precision, recall, F1, ROC AUC, confusion matrix,
   Brier score, majority-class baseline, a **price-only SVM** (does sentiment help?), SVR MAE vs "tomorrow = today",
   permutation importance.
10. **Save** a refit-on-all-data bundle to `models/<TICKER>_svm.joblib`.

After changing the training logic, retrain existing models from the Admin page to use feature-set selection and the
return-model baseline check. Saved models created before this check use the last close as the next-close estimate
until retrained.

## 9. Limitations - please read

- Next-day direction is close to a coin flip. 52 to 56% accuracy on real data is normal; above 65% usually means leakage.
- **Train/serve mismatch**: you train on dense historical headlines but predict from sparse live news.
- News timestamps are aligned at date level only (after-close news belongs to the next session).
- The backtest ignores fees, slippage and taxes. Educational project, not financial advice.

### Known limits of the account system (before a real public launch)

- No email verification and no two-factor authentication.
- Email address cannot be changed from the profile page.
<<<<<<< HEAD
- There is no user-management screen.
=======
- Only one admin (the first user); there is no user-management screen.
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
- Rate limits and the training lock live in one process and one SQLite file. For real traffic use a production WSGI
  server (e.g. gunicorn behind HTTPS) with a single worker, or move sessions/limits/data to a shared database.
- Run behind HTTPS and set `PRODUCTION=1`, `SECRET_KEY` and `BASE_URL`.

## 10. Ideas to extend

Walk-forward retraining, more tickers per model, relevance filtering of headlines, comparison with other models
(Logistic Regression, XGBoost, LSTM), email verification, admin user management, scheduled daily retraining.
