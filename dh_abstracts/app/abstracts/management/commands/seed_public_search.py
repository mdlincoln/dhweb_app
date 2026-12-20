import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from abstracts.models import Conference, License, Work, WorkType


class Command(BaseCommand):
    help = "Create or update records in the dedicated MDL-20 browser-test database."

    @transaction.atomic
    def handle(self, *args, **options):
        if os.environ.get("DJANGO_SETTINGS_MODULE") != "dhweb.local_browser_settings":
            raise CommandError(
                "Seed writes require dhweb.local_browser_settings; refusing to run."
            )
        if settings.DATABASES["default"]["HOST"] not in {
            "127.0.0.1",
            "::1",
            "localhost",
        }:
            raise CommandError("Seed writes require a loopback database host.")
        if settings.DATABASES["default"]["NAME"] != "mdl20_browser":
            raise CommandError("Seed writes require the mdl20_browser database.")
        if str(settings.DATABASES["default"]["PORT"]) != "55433":
            raise CommandError("Seed writes require the dedicated loopback port 55433.")
        if os.environ.get("MDL20_ALLOW_DISPOSABLE_SEED") != "1":
            raise CommandError(
                "Set MDL20_ALLOW_DISPOSABLE_SEED=1 only for the dedicated disposable "
                "browser-test database."
            )

        conference = Conference.objects.filter(
            year=2098, short_title="MDL-20 Local Search Test"
        ).first()
        if conference is None:
            conference = Conference(
                year=2098,
                short_title="MDL-20 Local Search Test",
            )
        conference.theme_title = "Isolated public search fixture"
        conference.city = "Pittsburgh"
        conference.entry_status = "c"
        conference.save()

        work_type, _ = WorkType.objects.get_or_create(title="MDL-20 browser test paper")
        license, _ = License.objects.get_or_create(
            title="MDL-20 Local Test License",
            defaults={
                "full_text": "Local browser-test fixture license.",
                "display_abbreviation": "MDL20-LOCAL",
                "url": "https://example.invalid/mdl20-local-test",
            },
        )

        records = (
            {
                "title": "MDL-20 deterministic search lighthouse",
                "full_text": (
                    "A local fixture containing the body-only phrase "
                    "quartzorbitvelvet for public search verification."
                ),
            },
            {
                "title": "MDL-20 search decoy record",
                "full_text": "This decoy does not contain the target body-only phrase.",
            },
        )
        for record in records:
            work, _ = Work.objects.get_or_create(
                conference=conference,
                title=record["title"],
                defaults={
                    "work_type": work_type,
                    "full_text": record["full_text"],
                    "full_text_type": "txt",
                    "url": "",
                    "full_text_license": license,
                },
            )
            work.work_type = work_type
            work.full_text = record["full_text"]
            work.full_text_type = "txt"
            work.url = ""
            work.full_text_license = license
            work.save()

        self.stdout.write(
            self.style.SUCCESS(
                "Seeded MDL-20 target and decoy in the dedicated browser-test database."
            )
        )
