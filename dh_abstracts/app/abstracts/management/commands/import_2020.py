from django.core.management.base import BaseCommand
from abstracts import models
import re
import csv
from django.db import transaction


class Command(BaseCommand):
    help = "One-time load of DH 2020"

    def add_arguments(self, parser):
        pass

    @transaction.atomic
    def handle(self, *args, **options):
        conference = models.Conference.objects.get(id=495)
        models.Work.objects.filter(conference=conference).delete()
        with open("/vol/data/metadata_V4.csv", "r") as csvfile:
            for work in csv.DictReader(csvfile):
                print(work)
                self._import_work(work, conference)
        for author in models.Author.objects.all():
            author.save()

    def _import_work(self, work, conference):
        authors = self._get_authors(work)
        institutions = self._get_institutions(work)
        keywords = [
            models.Keyword.objects.get_or_create(title=keyword.strip())[0]
            for keyword in re.split(r"[,;]", work["keywords"])
        ]
        disciplines = [
            models.Discipline.objects.get_or_create(title=discipline.strip())[0]
            for discipline in re.split(r",", work["tg5_Disciplines_Fields_of_Study"])
        ]
        abstract = models.Work.objects.create(
            conference=conference,
            title=work["title_plain"],
            full_text=work["Abstract"],
            full_text_type="txt",
            work_type=models.WorkType.objects.get_or_create(title=work["acceptance"])[
                0
            ],
        )
        abstract.keywords.set(keywords)
        abstract.disciplines.set(disciplines)
        for author_data in authors:
            author = author_data["author_object"]
            if author is None:
                author = models.Author.objects.create()
            authorship = models.Authorship.objects.get_or_create(
                work=abstract,
                appellation=author_data["appellation_object"],
                author=author,
            )[0]
            for institution_no in author_data["institution_nos"]:
                name = next(
                    item["institution_name"]
                    for item in institutions
                    if item["institution_no"] == institution_no
                )
                institution = models.Institution.objects.filter(name=name).first()
                if institution is None:
                    institution = models.Institution.objects.create(name=name)
                affiliation = models.Affiliation.objects.get_or_create(
                    department="", institution=institution
                )[0]
                authorship.affiliations.add(affiliation)

    def _get_authors(self, work):
        authors = []
        for raw_author in work["authors"].split(";"):
            name = re.match(r"^[^(]+", raw_author).group(0)
            name_parts = name.split(",")
            last_name = name_parts[0].strip()
            first_name = name_parts[1].strip()
            print(name)
            print(last_name)
            print(first_name)
            match = re.search(r"\(([0-9](?:,[0-9])*)\)", raw_author)
            institution_nos = (
                [int(number) for number in match.group(1).split(",")]
                if match is not None
                else [0]
            )
            appellation = models.Appellation.objects.get_or_create(
                first_name=first_name, last_name=last_name
            )[0]
            existing_author = models.Author.objects.filter(
                authorships__appellation__first_name=first_name,
                authorships__appellation__last_name=last_name,
            ).first()
            authors.append(
                {
                    "appellation_object": appellation,
                    "author_object": existing_author,
                    "institution_nos": institution_nos,
                }
            )
        print(authors)
        return authors

    def _get_institutions(self, work):
        organizations = work["organisations"]
        if re.search(r"\d: ", organizations) is None:
            return [{"institution_no": 0, "institution_name": organizations}]
        return [
            {
                "institution_no": int(re.search(r"(\d)", item).group(1)),
                "institution_name": re.search(r"\d: (.+)", item).group(1),
            }
            for item in re.findall(r"\d:[^0-9;]+", organizations)
        ]
