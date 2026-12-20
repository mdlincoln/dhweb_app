# Repository guidance

## Local development tooling

The production image and deployment stack are defined by `dh_abstracts/Dockerfile`,
`dh_abstracts/requirements.txt`, `docker-compose.yml`, `pipeline/`, and `package/`.
Keep those files unchanged for local development tooling work. The opt-in local layer
uses `dh_abstracts/Dockerfile.dev` and `docker-compose.dev.yml`; it is not the production
runtime or deployment configuration:

```sh
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

See the README for the Compose version, local environment and migration steps. The
dev image uses pinned uv to install the locked Django 5.2 application from
`pyproject.toml` and `uv.lock` into `/opt/venv`, outside the source bind mount.
The image excludes dev tools such as Ruff. The unchanged production recipe still
uses `requirements.txt`. The dev container runs from `/vol/dh/app` and keeps `/vol/static_files`
as the static mount. Host tooling can be synced with `uv sync --project dh_abstracts
--only-group dev --no-install-project`. Browser tests instead use the locked application
environment (`uv sync --project dh_abstracts --frozen`, then activate
`dh_abstracts/.venv`) and a dedicated `mdl20_browser` database on the overlay's loopback
PostgreSQL 17 instance, created with the documented disposable `mdl33` role. Never use
production credentials or databases for browser tests. Local Django 5.2 results do not
verify the unchanged production Django 3.2.14 runtime. Use Ruff with the project config
and explicit Python targets:

```sh
uv run --project dh_abstracts ruff check --config dh_abstracts/pyproject.toml dh_abstracts/app locust/locustfile.py
uv run --project dh_abstracts ruff format --config dh_abstracts/pyproject.toml --check dh_abstracts/app locust/locustfile.py
```

The current baseline has pre-existing Ruff findings and formatter differences. Do not
apply broad automatic fixes or mass formatting as part of a replay without separate
review. Ruff excludes migrations and `app/dhweb/settings.py` from its checks.

## Testing

- Tests live in `dh_abstracts/app/abstracts/tests/` and use `fixtures = ["test.json"]`.
- `CachelessTestCase` in `test_views.py` clears the configured cache; use it for
  view tests that depend on cache state.
- MDL-33 corrected the five previously reported failing tests. Its recorded verification
  passed all 204 tests in the local development image with PostgreSQL 12.11
  and the fork's configured file-based cache.
- For this fork's local Compose environment, start the `app`, `postgres`, and `memcached`
  services as documented in the README, then run the suite inside the app container:

  ```sh
  docker-compose -p dh-abstracts-dev -f docker-compose.yml -f docker-compose.dev.yml exec app python manage.py test --parallel 1
  ```

  The app requires a local `.env` with `POSTGRES_DB`, `POSTGRES_USER`,
  `POSTGRES_PASSWORD`, `DH_SECRET`, and `ALLOWED_HOSTS`; Compose 2.24.4+ is required by
  the development overlay. The development image installs the locked Django 5.2
  dependencies using uv. Keep the test run isolated from any live database or cache.
- Regenerate the test fixture after model/data changes only in a disposable test database.
- Load testing uses Locust (`locust/locustfile.py`) and requires `data/all_ids.json`,
  produced by `python manage.py dump_ids`.

## Data and deployment safety

Do not inspect database dumps or change deployment behavior while working on local
prerequisites. Never run production/deployment commands as part of this setup.

## Scoped guidance

- `dh_abstracts/app/abstracts/AGENTS.md` covers app-level responsibilities, migration
  safety, and focused checks.
- `dh_abstracts/app/abstracts/models/AGENTS.md` covers model modules, import boundaries,
  and persistence.
- `dh_abstracts/app/dhweb/AGENTS.md` covers Django project configuration.
