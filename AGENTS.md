# Repository guidance

## Local development tooling

The production image and deployment stack are defined by `dh_abstracts/Dockerfile`,
`dh_abstracts/requirements.txt`, `docker-compose.yml`, `pipeline/`, and `package/`.
Keep those files unchanged for local development tooling work. The opt-in local layer
uses `dh_abstracts/Dockerfile.dev` and `docker-compose.dev.yml`:

```sh
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up --build
```

See the README for the Compose version, local environment and migration steps. The
dev image installs pinned uv and uses it to install the legacy `requirements.txt` into
`/opt/venv`, outside the source bind mount. The separate dev lock pins host tools;
Ruff is not installed in the image. Keep the existing dependency list in `requirements.txt` as the
only application dependency definition while the later dependency-migration ticket
replays. The dev container runs from `/vol/dh/app` and keeps `/vol/static_files` as the
static mount. Host tooling can be synced with `uv sync --project dh_abstracts
--only-group dev --no-install-project`. Use Ruff with the project config and explicit
Python targets:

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
  the development overlay. The development image installs the locked legacy application
  requirements using uv. Keep the test run isolated from any live database or cache.
- Regenerate the test fixture after model/data changes only in a disposable test database.
- Load testing uses Locust (`locust/locustfile.py`) and requires `data/all_ids.json`,
  produced by `python manage.py dump_ids`.

## Data and deployment safety

Do not inspect database dumps or change deployment behavior while working on local
prerequisites. Never run production/deployment commands as part of this setup.
