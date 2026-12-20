"""Settings for the opt-in Django 5.2 development runtime."""

from pathlib import Path

from .settings import *  # noqa: F403

INSTALLED_APPS = [*INSTALLED_APPS, "crispy_bootstrap4"]  # noqa: F405
CRISPY_ALLOWED_TEMPLATE_PACKS = ("bootstrap4",)
CRISPY_TEMPLATE_PACK = "bootstrap4"
DAL_BUNDLED_ASSETS = True

# Compose mounts both directories as writable development volumes. Ensure their
# expected destinations exist without changing the production settings module.
Path(STATIC_ROOT).mkdir(parents=True, exist_ok=True)  # noqa: F405
Path(DATA_OUTPUT_PATH).mkdir(parents=True, exist_ok=True)  # noqa: F405
