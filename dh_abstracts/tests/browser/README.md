# Local public-search browser test

This is a deterministic anonymous-browser smoke test for public works search and work detail. It uses a dedicated Django settings module and an idempotent fixture command. Do not use `make wipe`, the default Compose services, or a shared/production database for this test.

## Prerequisites

- Docker Compose 2.24.4 or newer and a local `.env` for the opt-in development overlay, with its disposable role configured as `POSTGRES_USER=mdl33` and `POSTGRES_PASSWORD=mdl33-local-only`. Do not point this at production credentials. The overlay runs Django 5.2 using `dhweb.dev_settings` and a separate PostgreSQL 17 volume; it does not change the default production runtime or stack.
- Python 3.12 and uv. From the repository root, create the locked application environment and activate it:

  ```sh
  uv sync --project dh_abstracts --frozen
  source dh_abstracts/.venv/bin/activate
  ```
- Node.js 20 or newer and the Playwright Chromium browser.
- No Memcached instance is needed by the browser settings; they use process-local caching.

From this directory, install the browser runner and its Chromium binary:

```sh
npm install
npx playwright install chromium
```

The manifest pins the browser runner separately from Django's application dependencies.

## Configure and prepare the disposable database

Start the opt-in development overlay, which binds its separate PostgreSQL 17 service to loopback port `55437`. Do not point this test at the base Compose database, any shared database, or production. In one terminal from the repository root, configure the browser process explicitly:

```sh
export DJANGO_SETTINGS_MODULE=dhweb.local_browser_settings
export PYTHONPATH="$PWD/dh_abstracts/app"
export POSTGRES_DB=mdl20_browser
export POSTGRES_USER=mdl33
export POSTGRES_PASSWORD=mdl33-local-only
export DH_SECRET=local-browser-test-only
export MDL20_ALLOW_DISPOSABLE_SEED=1

# In a separate terminal, start only the development database service:
docker-compose -p dh-abstracts-dev -f docker-compose.yml -f docker-compose.dev.yml up -d postgres
```

The browser settings require their own database named `mdl20_browser`. Create it once, and only when it does not already exist, with the disposable `mdl33` role on the dedicated loopback PostgreSQL instance:

```sh
PGPASSWORD=mdl33-local-only createdb \
  --host=127.0.0.1 --port=55437 --username=mdl33 mdl20_browser
```

If `createdb` reports that the database already exists, stop and verify that it is your disposable browser-test database; do not drop or reuse a database of unknown purpose. With the activated Python environment and browser variables set, run migrations and seeds only against this database:

```sh
cd dh_abstracts/app
python manage.py migrate
python manage.py seed_public_search
```

The settings module rejects any other database name. The seed command additionally requires the local browser settings, a loopback database host, and the explicit `MDL20_ALLOW_DISPOSABLE_SEED=1` opt-in. If this database already exists and you do not know it is disposable, stop rather than dropping or reusing it. When finished, remove only the dedicated test database if you created it, or stop the disposable PostgreSQL instance you started for this test.

## Run

From `dh_abstracts/tests/browser` with the variables above set in the environment:

```sh
npm run test:public-search
```

Playwright starts Django bound only to `127.0.0.1:8765` and refuses to reuse an existing listener. The browser test is read-only: it checks the anonymous works page, the single expected full-text search result, navigation to its detail page, and visibility of seeded public text. Setup creates or updates two fixture works and gives them a test-only license; rerunning the seed updates those same fixtures.

## Staff editor path

The editor test uses a separate synthetic work and a non-superuser staff account. With the disposable database configured as above, run one of these alternatives from the repository root:

```sh
(cd dh_abstracts/app && python manage.py seed_editor_browser) && \
  (cd dh_abstracts/tests/browser && npm run test:editor-work)

(cd dh_abstracts/app && python manage.py seed_editor_browser) && \
  (cd dh_abstracts/tests/browser && npm run test:browser)
```

Reseed before every editor run: the test verifies that the edited work title and authorship persist after reload. Seeding resets the marked fixture in place and does not remove other works. It requires the same dedicated database, local settings, and opt-in as the public seed. Seed the public fixtures as described above before running the combined suite.

For related browser paths, add a spec using the isolated local settings. CI/CD integration is intentionally out of scope.
