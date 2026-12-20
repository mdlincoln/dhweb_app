from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from abstracts.models import Organizer


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "mdl24-query-census",
            "TIMEOUT": 600,
        }
    }
)
class QueryCensusTest(TestCase):
    fixtures = ["test.json"]

    @classmethod
    def setUpTestData(cls):
        cls.editor = get_user_model().objects.create_user(
            username="query-census-editor", password="query-census", is_staff=True
        )

    def test_print_fixture_route_query_census(self):
        client = self.client
        route_counts = {}
        route_contexts = {}
        for route_name in ("author_list", "work_list"):
            cache.clear()
            with CaptureQueriesContext(connection) as queries:
                response = client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)
            self.assertIsNotNone(response.context)
            self.assertGreater(len(queries), 0)
            route_counts[("anonymous", route_name)] = len(queries)
            route_contexts[route_name] = response.context

        client.force_login(self.editor)
        for route_name in ("full_organizer_list", "author_institution_list"):
            with CaptureQueriesContext(connection) as queries:
                response = client.get(reverse(route_name))
            self.assertEqual(response.status_code, 200)
            route_counts[("staff", route_name)] = len(queries)
            route_contexts[route_name] = response.context

        organizers = route_contexts["full_organizer_list"]["organizer_list"]
        with CaptureQueriesContext(connection) as unprefetched_queries:
            unprefetched = list(Organizer.objects.all())
            for organizer in unprefetched:
                list(organizer.conferences_organized.all())
        with CaptureQueriesContext(connection) as prefetched_queries:
            prefetched = list(Organizer.objects.prefetch_related("conferences_organized"))
            for organizer in prefetched:
                list(organizer.conferences_organized.all())
        self.assertEqual(len(unprefetched_queries), 1 + len(organizers))
        self.assertEqual(len(prefetched_queries), 2)

        institution_context = route_contexts["author_institution_list"]
        author_rows = sum(
            institution.affiliated_authors.count()
            for institution in institution_context["institution_list"]
        )
        with CaptureQueriesContext(connection) as before_author_work_counts:
            for institution in institution_context["institution_list"]:
                for author in institution.affiliated_authors:
                    author.works.count()
        with CaptureQueriesContext(connection) as after_author_work_counts:
            for institution in institution_context["institution_list"]:
                for author in institution.affiliated_authors:
                    _ = author.all_works_count
        self.assertEqual(
            len(before_author_work_counts) - len(after_author_work_counts), author_rows
        )

        print(
            "MDL24 census routes="
            f"{route_counts}; organizers={len(organizers)}; "
            f"organizer full queryset asserted: before={1 + len(organizers)}, "
            f"after=2; author rows={author_rows}; "
            f"institution author work counts: before={len(before_author_work_counts)}, "
            f"after={len(after_author_work_counts)}"
        )
