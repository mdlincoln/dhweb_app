# DH Conferences CRUD App

Application for editing, searching, and browsing historical DH conference abstracts.

Development lead: [Matthew Lincoln](https://matthewlincoln.net)

## Overview

This is a Django application orchestrated with Docker Compose, comprising 4 key services:

### nginx

The application is served behind nginx. `/nginx/nginx.template` shows the suggested formation of your `default.conf` file, setting up the reverse proxy to the Django service and serving the static files. the `/nginx` folder is passed as a volume to `/etc/nginx/conf.d` in the nginx docker container.

### memcached

Cache set up for Django

### postgres

The Django app relies on several [PostgreSQL-only functions and fields](https://docs.djangoproject.com/en/3.0/ref/contrib/postgres/fields/), including its serviceable full-text search. Data is stored in a named `db` docker volume.

`make backup` will dump the database to the `/data` folder

### django

This is the core Django service, which builds from `/dh_abstracts/Dockerfile`. The python libraries are specified in `/dh_abstracts/requirements.txt`, installed when the Dockerfile is built.

## Local development tooling

The local development layer is opt-in; the production Dockerfile, application
requirements, default Compose stack, and deployment pipeline remain unchanged. It
requires Docker Compose 2.24.4 or newer for `!override`. The overlay starts a loopback-only
Django server without nginx, reuses the `/vol/dh` source and `/vol/static_files` mounts,
and installs its Django 5.2 development runtime with uv into `/opt/venv`, outside the
source mount. Ruff runs on the host. The production recipe and `requirements.txt`
stay on Django 3.2.14. The shared application changes apply to both runtimes; this
change does not upgrade the production image. A production runtime upgrade requires
separate review.

Create a disposable local `.env` for the overlay from `.env.template` if needed. Use only
the dedicated local role (`POSTGRES_USER=mdl33`, `POSTGRES_PASSWORD=mdl33-local-only`)
and set `POSTGRES_DB=mdl20_browser`, `DH_SECRET`, and `ALLOWED_HOSTS=127.0.0.1` for
browser tests. The overlay uses its separate `db_pg17` volume and binds PostgreSQL 17 to
`127.0.0.1:55437`; keep that database disposable and never direct it at production. Start
the isolated Compose project on a free local app port:

```sh
DEV_APP_PORT=8001 docker-compose -p dh-abstracts-dev -f docker-compose.yml -f docker-compose.dev.yml up --build app postgres memcached
```

Once PostgreSQL is ready, apply migrations from another terminal before opening
`http://127.0.0.1:8001/`. This overlay selects `dhweb.dev_settings`; do not set that module
on the unchanged production/base runtime:

```sh
docker-compose -p dh-abstracts-dev -f docker-compose.yml -f docker-compose.dev.yml exec app python manage.py migrate
```

The default base Compose file remains unchanged for deployment. For host Ruff checks,
install the developer tool into the project-local environment with
`uv sync --project dh_abstracts --only-group dev --no-install-project`, then run:

```sh
uv run --project dh_abstracts ruff check --config dh_abstracts/pyproject.toml dh_abstracts/app locust/locustfile.py
uv run --project dh_abstracts ruff format --config dh_abstracts/pyproject.toml --check dh_abstracts/app locust/locustfile.py
```

Use `docker-compose -p dh-abstracts-dev -f docker-compose.yml -f docker-compose.dev.yml down`
when finished.

## Deployment

Running this stack locally or in production requires an `.env` file based on `.env.template`, with selected db password and secret, and the proper hostname, email server etc.

In production we currently use gunicorn to serve, so the `SERVE_COMMAND` is set to `'gunicorn dhweb.wsgi -b 0.0.0.0:8000 -w $SOME_INT'` where the number of workers `$SOME_INT` is appropriate to the number of cores on the deployent machine.

## Updates

Update nginx, memcached, and postgres versions by incrementing their version tags in `docker-compose.yml`

Update underlying Python version in `dh_abstracts/Dockerfile`

Update python packages in `requirements.txt`. The local development overlay currently uses Django 5.2 from
`dh_abstracts/pyproject.toml`; production remains on Django 3.2.14 and its original
packages. Shared template/view changes in this replay are limited to APIs available in
both runtimes, including POST-only logout and compatible escaped messages. The TEI
validation-copy helper is used by the XML import path and needs an operator decision
before deploying with Django 3.2: either upgrade the production image/dependencies to the
supported dev runtime, or explicitly validate that helper against the legacy production
environment. Do not assume the local overlay proves production compatibility.
