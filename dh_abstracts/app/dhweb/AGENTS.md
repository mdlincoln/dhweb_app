# Project configuration guidance

This package is the Django project configuration (`settings.py`, root `urls.py`, and
WSGI entry point), not the `abstracts` app. Keep project-wide configuration here and
app/domain behavior in `abstracts/`.

When changing `INSTALLED_APPS`, middleware, database, cache, templates, or URL wiring,
check Django's import paths, PostgreSQL configuration, and the active settings module's
cache backend. The application is registered as `abstracts.apps.AbstractsConfig`.
Keep its app label `abstracts` stable: model labels and migration history refer to it.
Avoid changing settings in ways that imply a model-label or schema rename.

For a settings or URL change, run `python manage.py check` from `dh_abstracts/app/`
with the project's required environment variables and services configured. Use the
fork's documented opt-in Compose overlay and disposable local database for local checks;
do not use production credentials or databases. If a change also touches model imports
or schema, follow `../abstracts/AGENTS.md` for the exact Tach and migration checks. Do not
use destructive database reset commands as a check. Local Django 5.2 results do not
verify the unchanged production Django 3.2.14 runtime.
