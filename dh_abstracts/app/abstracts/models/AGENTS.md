# Model package guidance

Keep model definitions in the module that owns their domain, and preserve the public
re-exports in `__init__.py` (`abstracts.models` is the compatibility import path used
throughout the app and Django discovers models through this package).

## Module responsibilities

- `base.py`: abstract `ChangeTrackedModel` and PostgreSQL full-text `TextIndexedModel`.
- `works.py`: `Work`, its full-text search-vector update, and work relationships.
- `entities.py`: conferences, series, organizers, institutions, countries, documents,
  and file-import tracking; includes TEI import/validation behavior.
- `collections.py`: tags and controlled vocabularies (`Keyword`, `Language`, `Topic`,
  `WorkType`, `License`).
- `attributes.py`: author attributes such as `Appellation` and `Affiliation`.
- `authorship.py`: `Author` and `Authorship`, joining works to author attributes.
- `__init__.py`: imports the public model API from these six modules; keep it aligned
  with the `__all__` list.

## Import boundaries and persistence

`dh_abstracts/tach.toml` rejects unused `depends_on` entries when `exact = true` and
includes string imports. Keep inter-module imports within its allowlists: `base` and
`collections` have no model-module dependencies; `works` depends on `base`; `attributes`
on `authorship` and `entities`; `authorship` on `attributes`, `base`, and `works`;
`entities` on `attributes`, `authorship`, `base`, `collections`, and `works`; and the
package re-export module on all six. The existing cycles among `attributes`,
`authorship`, and `entities` are explicitly permitted by the allowlists. Tach has
circular-dependency enforcement disabled because it cannot exempt just those cycles;
do not add import edges beyond the allowlists. Django relation strings such as
`"abstracts.Conference"` are model labels, not Python imports.

Keep the Django app label `abstracts` unchanged. Migrations contain durable references
to this app and its model names. Preserve existing migration files and names, including
historical spelling such as `FileImportMessgaes`; make schema or data changes with a new
migration, inspect its operations, and assess reversibility, locking, and production data
impact. Avoid hand-editing migration history or testing via destructive database reset
targets.

After model/import changes, from `dh_abstracts/` run `uv run --frozen tach check`.
From `dh_abstracts/app/`, run `python manage.py makemigrations --check --dry-run abstracts`
and focused model tests (`python manage.py test abstracts.tests.test_models`) when the
configured PostgreSQL environment is available. For the fork's local development setup,
use the documented Compose overlay and disposable local database only; never use
production credentials or databases. `python manage.py check` is the focused
configuration check. The models use PostgreSQL full-text search; SQLite is not a valid
substitute. Local Django 5.2 results do not verify the unchanged production Django 3.2.14
runtime.
