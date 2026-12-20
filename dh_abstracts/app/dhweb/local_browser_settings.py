"""Loopback-only settings for the disposable MDL-20 browser test database."""

import os
from pathlib import Path

# The fork's base settings read these values during import. Confine the
# browser run to loopback and to worktree-local static and export directories.
app_directory = Path(__file__).resolve().parents[1]
os.environ["POSTGRES_HOST"] = "127.0.0.1"
os.environ["STATIC_ASSETS_PATH"] = str(app_directory / ".browser-static")
os.environ["DATA_OUTPUT_PATH"] = str(app_directory / ".browser-data")

from .settings import *  # noqa: F403,E402

DATABASE_NAME = "mdl20_browser"
if os.environ.get("POSTGRES_DB") != DATABASE_NAME:
    raise RuntimeError(
        f"Local browser settings require POSTGRES_DB={DATABASE_NAME!r}; refusing "
        "to connect to another database."
    )

DATABASES["default"]["NAME"] = DATABASE_NAME  # noqa: F405
DATABASES["default"].update(  # noqa: F405
    HOST="127.0.0.1", PORT=55433, OPTIONS={"hostaddr": "127.0.0.1"}
)
Path(STATIC_ROOT).mkdir(parents=True, exist_ok=True)  # noqa: F405

# Anonymous view caching must not leak across runs or reuse stale fixture pages.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "mdl20-browser-test",
        "TIMEOUT": 0,
    }
}

ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
DEBUG = True
COMPRESS_ROOT = STATIC_ROOT  # noqa: F405
COMPRESS_ENABLED = True
COMPRESS_OFFLINE = False

# DEBUG enables Django's runserver static-file handler for this local-only app.
