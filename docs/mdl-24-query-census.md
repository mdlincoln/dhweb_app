# MDL-24 query census (pre-split reference for MDL-26)

This fixture-backed census counts SQL statements, not rows or elapsed time. The
route scope is explicit because the public routes and editor routes are measured
under different sessions.

## Current fixture counts

The fork replay was measured on Django 5.2.20 with disposable PostgreSQL 17.12:

| Session | Route | Queries |
| --- | --- | ---: |
| Anonymous, cold cache | `author_list` | 5 |
| Anonymous, cold cache | `work_list` | 11 |
| Staff | `full_organizer_list` | 5 |
| Staff | `author_institution_list` | 20 |

The scoped checks measured 3 → 2 queries for two organizers and 9 → 4 queries
for the work-count loop over five author rows. Run `QueryCensusTest` to repeat
these measurements; route totals are observations, not fixed assertions.

For `author_institution_list`, the old template evaluated `author.works.count()`
for every displayed author. That manager count includes every work authored by the
person, including works with no affiliation to the institution currently listing
them. The existing `n_works` annotation is different: it is calculated on the
author queryset filtered through that institution and is used to order authors.
It remains the ordering value, not the badge value.

The badge uses a separate correlated `all_works_count` annotation over all of the
author's authorship records. A regression test creates an additional authorship
without this institution's affiliation, verifies the institution-scoped `n_works`
ordering value remains unchanged, and verifies the rendered badge equals
`author.works.count()`. Its captured rendering SQL also asserts there is no
standalone per-author `COUNT(*)` query against the authorship table.

The organizer list prefetches `conferences_organized`. For the fixture organizers,
the scoped relation-access comparison is one base query plus one relation query per
organizer without prefetch, versus two queries with prefetch. The route-level
scaling regression adds four organizers, checks that the full route query count
does not increase, and asserts that the organizer, its linked conference, and
editor controls render.

## Reproduce

Start only the app and its local dependencies using the fork's documented
Compose overlay. From the repository root, run:

```bash
docker-compose -p dh-abstracts-dev -f docker-compose.yml -f docker-compose.dev.yml up --build -d app postgres memcached
docker-compose -p dh-abstracts-dev -f docker-compose.yml -f docker-compose.dev.yml exec app python manage.py test \
  abstracts.tests.test_query_census \
  abstracts.tests.test_views.AuthorInstitutionFullListViewTest \
  abstracts.tests.test_views.OrganizerListViewTest \
  --parallel 1 -v 1
```

Use the local `.env` values and Compose version requirements documented in the
repository README. Django creates and destroys its own test database for this
suite. Do not point the test runner at a non-test database or use production
credentials. The census run prints measured counts for the selected fork runtime;
those counts are not asserted as fixed parent-environment values.

## Remaining candidate

The author badge and organizer relation loop are covered above. The route census
exercises default ordering, not explicit filters. Further work on institution
author-row construction should preserve filtering, ordering, and displayed counts.
