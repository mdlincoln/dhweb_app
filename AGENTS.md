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

## Data and deployment safety

Do not inspect database dumps or change deployment behavior while working on local
prerequisites. Never run production/deployment commands as part of this setup.
