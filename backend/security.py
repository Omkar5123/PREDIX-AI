"""Centralized request rate limiting configuration."""
import os
import warnings
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

_storage = os.environ.get("RATELIMIT_STORAGE_URI") or os.environ.get("REDIS_URL")
if not _storage:
    _storage = "memory://"
    if os.environ.get("PRODUCTION") == "1":
        warnings.warn(
            "No Redis rate-limit store configured. Limits are per-process and reset on restart; "
            "set RATELIMIT_STORAGE_URI to a private Redis URL for production.", RuntimeWarning
        )

limiter = Limiter(
    key_func=get_remote_address,
<<<<<<< HEAD
    default_limits=["5000 per day", "900 per hour"],
=======
    default_limits=["600 per day", "120 per hour"],
>>>>>>> f1211aeb38cd8b0708c9da9628c8e9fac4c9b2ed
    storage_uri=_storage,
    strategy="fixed-window",
)
