import os

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from abstracts.models import Appellation, Authorship, Author, Conference, Work, WorkType


CONFERENCE_YEAR = 2099
CONFERENCE_TITLE = "MDL-34 Local Editor Test"
WORK_TITLE = "MDL-34 seeded editor work"
WORK_MARKER = "fixture-marker:mdl34-editor-work-9c4e"
STAFF_USERNAME = "mdl34-browser-editor"
STAFF_PASSWORD = "mdl34-synthetic-password"


def _require_disposable_browser_database():
    if os.environ.get("DJANGO_SETTINGS_MODULE") != "dhweb.local_browser_settings":
        raise CommandError(
            "Seed writes require dhweb.local_browser_settings; refusing to run."
        )
    database = settings.DATABASES["default"]
    if database["HOST"] not in {"127.0.0.1", "::1", "localhost"}:
        raise CommandError("Seed writes require a loopback database host.")
    if database["NAME"] != "mdl20_browser":
        raise CommandError("Seed writes require the mdl20_browser database.")
    if str(database["PORT"]) != "55433":
        raise CommandError("Seed writes require the dedicated loopback port 55433.")
    if os.environ.get("MDL20_ALLOW_DISPOSABLE_SEED") != "1":
        raise CommandError(
            "Set MDL20_ALLOW_DISPOSABLE_SEED=1 only for the dedicated disposable "
            "browser-test database."
        )


class Command(BaseCommand):
    help = "Reset the synthetic staff user and work for the local editor browser test."

    @transaction.atomic
    def handle(self, *args, **options):
        _require_disposable_browser_database()

        staff_user, _ = User.objects.get_or_create(username=STAFF_USERNAME)
        staff_user.is_active = True
        staff_user.is_staff = True
        staff_user.is_superuser = False
        staff_user.set_password(STAFF_PASSWORD)
        staff_user.save()

        conference = Conference.objects.filter(
            year=CONFERENCE_YEAR,
            short_title=CONFERENCE_TITLE,
        ).first()
        if conference is None:
            conference = Conference(
                year=CONFERENCE_YEAR,
                short_title=CONFERENCE_TITLE,
            )
        conference.theme_title = "Isolated editor fixture"
        conference.city = "Pittsburgh"
        conference.entry_status = "c"
        conference.save()

        marker_works = Work.objects.filter(full_text__contains=WORK_MARKER)
        if marker_works.count() > 1:
            raise CommandError(
                "The MDL-34 fixture marker is ambiguous; refusing to seed."
            )
        work = marker_works.first()
        if work is not None and work.conference_id != conference.pk:
            raise CommandError(
                "The MDL-34 fixture marker is attached to another conference; "
                "refusing to seed."
            )
        if work is None:
            work = Work(conference=conference)

        work_type, _ = WorkType.objects.get_or_create(title="MDL-34 browser test paper")
        work.title = WORK_TITLE
        work.work_type = work_type
        work.full_text = (
            f"Synthetic local editor fixture. {WORK_MARKER} "
            "This record is only for browser verification."
        )
        work.full_text_type = "txt"
        work.url = ""
        work.user_last_updated = None
        work.save()

        authorships = Authorship.objects.filter(work=work).order_by("pk")
        if authorships.count() > 1:
            raise CommandError(
                "The MDL-34 fixture work has multiple authorships; refusing to seed."
            )
        appellation, _ = Appellation.objects.get_or_create(
            first_name="Casey", last_name="Fixture"
        )
        authorship = authorships.first()
        if authorship is None:
            authorship = Authorship(work=work, author=Author.objects.create())
        authorship.authorship_order = 1
        authorship.appellation = appellation
        authorship.user_last_updated = None
        authorship.save()
        authorship.affiliations.clear()

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {WORK_TITLE!r} and synthetic staff account in the "
                "dedicated browser-test database."
            )
        )
