<<<<<<< HEAD
# PREDIX-AI: Railway security configuration
=======
# Railway security configuration
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed

The code changes below are not active on the live site until this project is deployed.

## Required Railway Variables

Set these in the Railway service's Variables panel:

- `PRODUCTION=1`
- `SECRET_KEY`: a persistent random secret of at least 32 characters. Generate locally with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- `DATABASE_PATH=/data/app.db` (if you mount a Railway Volume at `/data`).
- `RATELIMIT_STORAGE_URI`: private Redis connection URL. Prefer Railway's Redis service and use its private connection URL. Without this, rate limits fall back to per-process memory and are not reliable across multiple workers/restarts.
- `BASE_URL=https://stock-sentiment-svm-production.up.railway.app`

Do not commit these values or place secrets in source code.

## Persistent SQLite storage

1. In Railway, add a Volume to the web service.
2. Mount it at `/data`.
3. Set `DATABASE_PATH=/data/app.db`.
4. Keep one Gunicorn worker when using SQLite, unless you have explicitly tested concurrent access and locking. For a larger deployment, migrate to managed PostgreSQL.
5. Back up the volume regularly and test restoring a backup.

If the existing production database is currently stored in the old ephemeral `instance` directory, mounting a volume does not automatically migrate that database. Export/copy the existing database to `/data/app.db` before switching `DATABASE_PATH`; otherwise the app will start with a new empty database. Preserve the old database backup first.

## Administrator account

Public registration now always creates a normal user. Create or promote an administrator from a trusted Railway shell/one-off command or locally against a secure copy of the production database:

`python backend/create_admin.py`

The command uses `DATABASE_PATH` and `INSTANCE_DIR`. Do not expose this script as a web route. On Railway, run it only in an authenticated shell/session with access to the mounted volume. Existing administrator accounts remain administrators.

## Deploy and verify

1. Review the code and commit it to your repository.
2. Configure the variables and volume above before deploying.
3. Deploy the updated project.
4. Confirm registration cannot create an administrator.
5. Confirm an existing administrator can still access `/admin`.
6. Confirm changing/resetting a password signs out all previous sessions.
7. Confirm response headers include HSTS, CSP, `X-Frame-Options`, and `X-Content-Type-Options` over HTTPS.
8. Confirm repeated login attempts receive HTTP 429. Use a Redis-backed limiter for production multi-instance enforcement.
9. Test backup restoration before relying on the database for important user data.

## Important behavior changes

- New passwords must be at least 12 characters. Existing password hashes remain valid; users are not forced to reset immediately.
- Maximum HTTP request body is now 2 MB. Increase only if a documented endpoint genuinely needs larger uploads.
- Production startup now fails if `SECRET_KEY` is absent or shorter than 32 characters.
- Session version migration invalidates old sessions that do not contain the new version field; users may need to sign in again after deployment.
