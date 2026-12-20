# Django app guidance

This directory is the `abstracts` Django app. Its configured app name and existing
Django app label are both `abstracts` (`AbstractsConfig` sets `name = "abstracts"`;
there is no custom `label`). Preserve that identity: model labels and historical
migration references use it, and renaming it is not a routine package rename.

- App modules provide the domain models, views, forms, routes, admin, management
  commands, templates, and tests. Keep responsibilities in the existing modules and
  follow their established patterns; model implementations live in `models/`.
- Keep model imports and re-exports compatible with `abstracts.models`, which is used
  by app code and by Django's model discovery. Before changing model imports, check
  `dh_abstracts/tach.toml`: its exact allowlists define permitted model-module edges.
  Run `cd dh_abstracts && uv run --frozen tach check` after changing those edges.
- Treat migrations as the durable schema/data history. Do not edit, renumber, squash,
  or delete applied migrations. Add a new migration for schema changes; review generated
  operations and any data migration for reversibility, locking, and production data
  safety. Never run destructive database targets (`make wipe`, `make blank`) as a
  migration check.
- Focused checks: from `dh_abstracts/app`, run
  `python manage.py check` for app/config changes; for model changes run
  `python manage.py makemigrations --check --dry-run abstracts` and the relevant tests,
  e.g. `python manage.py test abstracts.tests.test_models`. These require a configured
  PostgreSQL environment. For the fork's opt-in local development environment, use the
  documented Compose overlay and its disposable `mdl20_browser` database; never use
  production credentials or databases. Do not substitute SQLite for PostgreSQL-backed
  search models. Local Django 5.2 results do not verify the unchanged production Django
  3.2.14 runtime.
- The current MDL-26 migration dry-run still reports eight inherited field operations.
  This is existing migration-state work, not part of this documentation replay; no
  migration files were changed here. Do not treat the dry-run as clean or resolve those
  operations without separate review.
