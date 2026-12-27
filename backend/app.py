"""
<<<<<<< HEAD
PREDIX-AI - Flask website + API.
=======
Stock Sentiment SVM - Flask website + API.
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed

Pages (served from frontend/pages):
  /            landing            /login  /register  /forgot  /reset   (guests)
  /dashboard   predictions        /profile   account settings         (signed-in only)
<<<<<<< HEAD
  /billing     trial + Pro subscription                                (signed-in only)

API: see auth.py (accounts) and billing.py (subscriptions). Training and prediction need a
running trial or an active Pro subscription; deleting models and bulk training are admin-only.
=======

API: see auth.py for accounts; model endpoints below require login, and
training / CSV upload require an administrator created through a trusted administrative process.
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed

Run:   python app.py            (DEMO_MODE=1 for synthetic data)
Env:   SECRET_KEY, PRODUCTION=1 (secure cookies), BASE_URL, PORT, SMTP_* (see mailer.py)
"""
import hmac
import json
import os
import secrets
import threading
<<<<<<< HEAD
import time
from datetime import date, datetime, timedelta
=======
from datetime import timedelta
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
from pathlib import Path

from flask import Flask, g, jsonify, redirect, request, send_from_directory, session
from werkzeug.middleware.proxy_fix import ProxyFix

from auth import (admin_required, current_user, ensure_csrf, login_required,
                  record_prediction)
from auth import bp as auth_bp
<<<<<<< HEAD
from billing import access_required, entitlement
from billing import bp as billing_bp
=======
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
from bulk_training import BulkTrainingManager
from data_collection import clean_ticker, fetch_prices, is_demo
from db import init_db
from predict import get_history, predict_ticker
from train import MODELS_DIR, model_path, train_model
from security import limiter

ROOT = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT / "frontend"
PAGES_DIR = FRONTEND_DIR / "pages"
INSTANCE_DIR = Path(os.environ.get("INSTANCE_DIR", ROOT / "instance"))

_train_lock = threading.Lock()
_bulk_training = BulkTrainingManager(
    INSTANCE_DIR / "bulk_training.json", train_model, _train_lock
)


def _load_secret_key() -> str:
    """SECRET_KEY env var, else a random key persisted in instance/secret_key."""
    if os.environ.get("SECRET_KEY"):
        key = os.environ["SECRET_KEY"]
        if len(key) < 32:
            raise RuntimeError("SECRET_KEY must contain at least 32 characters.")
        return key
    if os.environ.get("PRODUCTION") == "1":
        raise RuntimeError("Set a persistent SECRET_KEY in Railway Variables before production startup.")
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    path = INSTANCE_DIR / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        try:
            path.chmod(0o600)
        except OSError:
            pass
    return path.read_text().strip()


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, static_folder=str(FRONTEND_DIR / "assets"), static_url_path="/assets")
    INSTANCE_DIR.mkdir(parents=True, exist_ok=True)
    app.config.update(
        DATABASE=os.environ.get("DATABASE_PATH", str(INSTANCE_DIR / "app.db")),
        SECRET_KEY=_load_secret_key(),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("PRODUCTION") == "1",
<<<<<<< HEAD
        SESSION_COOKIE_NAME="__Host-predix_session" if os.environ.get("PRODUCTION") == "1" else "predix_session",
=======
        SESSION_COOKIE_NAME="__Host-stock_session" if os.environ.get("PRODUCTION") == "1" else "stock_session",
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,
    )
    if test_config:
        app.config.update(test_config)
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    # Railway terminates TLS at its reverse proxy. Trust one proxy hop for the
    # client IP and scheme so secure-cookie/rate-limit behavior is correct.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=0)
    init_db(app)
    limiter.init_app(app)
    app.register_blueprint(auth_bp)
<<<<<<< HEAD
    app.register_blueprint(billing_bp)
=======
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed

    # ------------------------------------------------------------- hooks
    @app.before_request
    def csrf_protect():
<<<<<<< HEAD
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.path.startswith("/api/") \
                and request.path != "/api/billing/webhook":  # authenticated by its HMAC signature
=======
        if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.path.startswith("/api/"):
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
            sent = request.headers.get("X-CSRF-Token", "")
            expected = session.get("csrf", "")
            if not expected or not hmac.compare_digest(sent, expected):
                return _error("Invalid or missing CSRF token. Reload the page and try again.", 403)

    @app.after_request
    def security_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        resp.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        if os.environ.get("PRODUCTION") == "1":
            resp.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
<<<<<<< HEAD
        script, style, connect, img, frame = "'self' https://cdnjs.cloudflare.com", "'self'", "'self'", "'self' data:", "'none'"
        if request.path == "/billing":  # Razorpay Checkout is allowed on the payment page only
            script += " https://checkout.razorpay.com"
            style += " 'unsafe-inline'"
            connect += " https://api.razorpay.com https://lumberjack.razorpay.com"
            img += " https://*.razorpay.com"
            frame = "https://api.razorpay.com https://checkout.razorpay.com"
        resp.headers["Content-Security-Policy"] = (
            f"default-src 'self'; script-src {script}; style-src {style}; img-src {img}; "
            f"connect-src {connect}; frame-src {frame}; object-src 'none'; "
=======
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' https://cdnjs.cloudflare.com; "
            "style-src 'self'; img-src 'self' data:; connect-src 'self'; "
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        )
        if request.path.startswith("/api/") or request.path in PAGE_ROUTES:
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.errorhandler(413)
    def too_large(_):
        return _error("Request too large (limit 2 MB).", 413)

    @app.errorhandler(404)
    def not_found(_):
        if request.path.startswith("/api/"):
            return _error("Not found.", 404)
        return send_from_directory(PAGES_DIR, "404.html"), 404

    # ------------------------------------------------------------- pages
    def page(name: str):
        return send_from_directory(PAGES_DIR, name)

    def guest_page(name: str):
        if current_user():
            return redirect("/dashboard")
        return page(name)

    def member_page(name: str):
        if not current_user():
            return redirect("/login?next=" + request.path)
        return page(name)

    def admin_page():
        user = current_user()
        if user is None:
            return redirect("/login?next=/admin")
        if not user["is_admin"]:
            return redirect("/dashboard")
        return page("admin.html")

    app.add_url_rule("/", "index", lambda: page("index.html"))
    app.add_url_rule("/login", "login_page", lambda: guest_page("login.html"))
    app.add_url_rule("/register", "register_page", lambda: guest_page("register.html"))
    app.add_url_rule("/forgot", "forgot_page", lambda: guest_page("forgot.html"))
    app.add_url_rule("/reset", "reset_page", lambda: page("reset.html"))
    app.add_url_rule("/dashboard", "dashboard_page", lambda: member_page("dashboard.html"))
    app.add_url_rule("/profile", "profile_page", lambda: member_page("profile.html"))
<<<<<<< HEAD
    app.add_url_rule("/billing", "billing_page", lambda: member_page("billing.html"))
    app.add_url_rule("/terms", "terms_page", lambda: page("terms.html"))
=======
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    app.add_url_rule("/admin", "admin_page", admin_page)

    # ------------------------------------------------------------- API
    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "demo_mode": is_demo()})

    @app.get("/api/price-history/<ticker>")
    @admin_required
    def price_history(ticker):
        try:
            symbol = clean_ticker(ticker)
            start = request.args.get("start", "2019-01-01")
            prices = fetch_prices(symbol, start=start)
        except ValueError as exc:
            return _error(str(exc))
        except Exception as exc:
            app.logger.exception("price history check failed for %s", ticker)
            return _error("Could not fetch price history. Please try again later.", 502)
        if prices.empty:
            return _error(f"No price history returned for {symbol} from {start}. Check the ticker and exchange.", 404)
        return jsonify({
            "ticker": symbol,
            "rows": len(prices),
            "start": str(prices.index[0].date()),
            "end": str(prices.index[-1].date()),
            "latest_close": round(float(prices["Close"].iloc[-1]), 2),
            "demo_mode": is_demo(),
        })

    @app.route("/api/admin/bulk-training", methods=["GET", "POST"])
    @admin_required
    def bulk_training():
        if request.method == "GET":
            return jsonify(_bulk_training.snapshot())

        if is_demo():
            return _error("Bulk training uses real NSE prices; restart the server without DEMO_MODE=1.", 409)

        body = request.get_json(silent=True) or {}
        start = body.get("start") or "2019-01-01"
        try:
            start = str(start)
            if len(start) != 10:
                raise ValueError
            from datetime import date
            date.fromisoformat(start)
        except ValueError:
            return _error("start must be a valid YYYY-MM-DD date.")

        action = body.get("action", "all")
        if not _train_lock.acquire(blocking=False):
            return _error("Another model operation is running. Try again in a minute.", 409)
        try:
            started, message = _bulk_training.start(action, start)
        finally:
            _train_lock.release()
        if not started:
            return _error(message, 409)
        return jsonify({"message": message, "job": _bulk_training.snapshot()}), 202

    @app.get("/api/models")
    @login_required
    def list_models():
        out = []
        for p in sorted(Path(MODELS_DIR).glob("*_metrics.json")):
            m = json.loads(p.read_text())
            trained_on_demo = m.get("data_source") == "synthetic demo data"
            if trained_on_demo != is_demo():
                continue
            out.append({"ticker": m["ticker"], "trained_at": m["trained_at"], "data_source": m["data_source"],
                        "accuracy": m["classifier"]["accuracy"], "roc_auc": m["classifier"]["roc_auc"]})
        return jsonify(out)

    def remove_model_files(tickers: list[str]):
        models_dir = Path(MODELS_DIR)
        removed = []
        errors = []
        for ticker in tickers:
            paths = (
                models_dir / f"{ticker}_svm.joblib",
                models_dir / f"{ticker}_metrics.json",
            )
            found = False
            for path in paths:
                try:
                    if path.exists():
                        path.unlink()
                        found = True
                except OSError as exc:
                    errors.append(f"{path.name}: {exc}")
            if found:
                removed.append(ticker)
        return removed, errors

    def model_management_busy():
        job_status = _bulk_training.snapshot().get("status")
        return job_status in ("loading_universe", "running")

    @app.delete("/api/admin/models/<ticker>")
    @admin_required
    def delete_model(ticker):
        try:
            ticker = clean_ticker(ticker)
        except ValueError as exc:
            return _error(str(exc))

        if not _train_lock.acquire(blocking=False):
            return _error("Training is in progress. Try deleting the model again when it finishes.", 409)
        try:
            if model_management_busy():
                return _error("Bulk training is in progress. Stop or finish it before deleting models.", 409)
            removed, errors = remove_model_files([ticker])
            if errors:
                app.logger.error("Failed to fully delete model %s: %s", ticker, "; ".join(errors))
                return _error(f"Could not fully delete {ticker}: {'; '.join(errors)}", 500)
            if not removed:
                return _error(f"No saved model files found for {ticker}.", 404)
            return jsonify({"deleted": removed})
        finally:
            _train_lock.release()

    @app.delete("/api/admin/models")
    @admin_required
    def delete_all_models():
        if not _train_lock.acquire(blocking=False):
            return _error("Training is in progress. Try deleting models again when it finishes.", 409)
        try:
            if model_management_busy():
                return _error("Bulk training is in progress. Stop or finish it before deleting models.", 409)
            models_dir = Path(MODELS_DIR)
            tickers = {
                path.name.removesuffix("_svm.joblib")
                for path in models_dir.glob("*_svm.joblib")
            }
            tickers.update(
                path.name.removesuffix("_metrics.json")
                for path in models_dir.glob("*_metrics.json")
            )
            removed, errors = remove_model_files(sorted(tickers))
            if errors:
                app.logger.error("Failed to fully delete all trained models: %s", "; ".join(errors))
                return _error(
                    f"Deleted {len(removed)} models, but some files could not be removed: {'; '.join(errors)}",
                    500,
                )
            return jsonify({"deleted": removed, "count": len(removed)})
        finally:
            _train_lock.release()

    @app.get("/api/metrics/<ticker>")
<<<<<<< HEAD
    @access_required
=======
    @login_required
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    def metrics(ticker):
        try:
            path = Path(MODELS_DIR) / f"{clean_ticker(ticker)}_metrics.json"
        except ValueError as exc:
            return _error(str(exc))
        if not path.exists():
            return _error(f"No trained model for {ticker.upper()}. Train one first.", 404)
        return jsonify(json.loads(path.read_text()))

    @app.get("/api/predict/<ticker>")
<<<<<<< HEAD
    @access_required
=======
    @login_required
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    def predict(ticker):
        try:
            result = predict_ticker(ticker)
        except ValueError as exc:
            return _error(str(exc))
        except FileNotFoundError as exc:
            return _error(str(exc), 404)
        except Exception as exc:  # network / data provider problems
            app.logger.exception("prediction failed")
            return _error("Prediction failed. Please try again later.", 500)
        record_prediction(current_user()["id"], result)
        return jsonify(result)

    @app.get("/api/history/<ticker>")
<<<<<<< HEAD
    @access_required
=======
    @login_required
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    def history(ticker):
        try:
            days = max(20, min(int(request.args.get("days", 120)), 500))
            backend = "vader"
            mpath = Path(MODELS_DIR) / f"{clean_ticker(ticker)}_metrics.json"
            if mpath.exists():
                backend = json.loads(mpath.read_text()).get("sentiment_backend", "vader")
            return jsonify(get_history(ticker, days, backend))
        except ValueError as exc:
            return _error(str(exc))
        except Exception as exc:
            app.logger.exception("history failed")
            return _error("Could not load history. Please try again later.", 500)

    @app.post("/api/train")
<<<<<<< HEAD
    @access_required
    @limiter.limit("10 per hour", key_func=lambda: f"train:{current_user()['id']}",
                   exempt_when=lambda: bool(current_user() and current_user()["is_admin"]))
=======
    @admin_required
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    def train():
        body = request.get_json(silent=True) or {}
        try:
            ticker = clean_ticker(body.get("ticker", ""))
        except ValueError as exc:
            return _error(str(exc))
<<<<<<< HEAD
        user = current_user()
        start = "2019-01-01"
        if user["is_admin"] and body.get("start"):
            try:
                start = date.fromisoformat(str(body["start"])).isoformat()
            except ValueError:
                return _error("start must be a valid YYYY-MM-DD date.")

        # Models are shared. A member's request reuses today's model instead of retraining it,
        # and can never shorten the history that everyone else relies on.
        if not user["is_admin"]:
            existing = Path(MODELS_DIR) / f"{ticker}_metrics.json"
            if existing.exists() and model_path(ticker, Path(MODELS_DIR)).exists():
                m = json.loads(existing.read_text())
                if (str(m.get("trained_at", ""))[:10] == datetime.now().date().isoformat()
                        and (m.get("data_source") == "synthetic demo data") == is_demo()):
                    return jsonify({"metrics": m, "log": [f"{ticker} was already trained today. Using that model."]})

        if not _train_lock.acquire(blocking=False):
            return _error("Another model is training. Try again in a minute.", 409)
        try:
            log_lines: list[str] = []
            result = train_model(ticker, start, log=log_lines.append, quick=not user["is_admin"])
            return jsonify({"metrics": result, "log": log_lines})
        except ValueError as exc:
            return _error(str(exc))
        except Exception:
            app.logger.exception("training failed")
            return _error("Training failed. Please try again later.", 500)
=======

        if not _train_lock.acquire(blocking=False):
            return _error("Another training job is running. Try again in a minute.", 409)
        try:
            log_lines: list[str] = []
            result = train_model(ticker, body.get("start") or "2019-01-01", log=log_lines.append)
            return jsonify({"metrics": result, "log": log_lines})
        except ValueError as exc:
            return _error(str(exc))
        except Exception as exc:
            app.logger.exception("training failed")
            return _error("Training failed. Check the server logs for details.", 500)
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
        finally:
            _train_lock.release()

    return app


<<<<<<< HEAD
PAGE_ROUTES = {"/", "/login", "/register", "/forgot", "/reset", "/dashboard", "/profile", "/billing", "/admin"}
=======
PAGE_ROUTES = {"/", "/login", "/register", "/forgot", "/reset", "/dashboard", "/profile", "/admin"}
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
app = create_app()

if __name__ == "__main__":
    Path(MODELS_DIR).mkdir(exist_ok=True)
    port = int(os.environ.get("PORT", 5000))
    print(f"Open http://127.0.0.1:{port}   (demo mode: {is_demo()})")
    app.run(host="127.0.0.1", port=port, debug=os.environ.get("FLASK_DEBUG") == "1")
