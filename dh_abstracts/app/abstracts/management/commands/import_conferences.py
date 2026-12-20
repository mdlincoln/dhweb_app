from glob import glob
from django.core.management.base import BaseCommand
from abstracts import models
import re
import csv
import datetime
from django.db import transaction


def get_country(s):
    try:
        return models.Country.objects.get(names__name=s)
    except:
        return None


def get_organizer(s):
    try:
        return models.Organizer.objects.get(abbreviation=s)
    except:
        try:
            return models.Organizer.objects.get(name=s)
        except:
            return models.Organizer.objects.create(name=s, abbreviation=s)


class Command(BaseCommand):
    help = "One-time load of DH conferences spreadsheet into the database"

    def add_arguments(self, parser):
        parser.add_argument("filepath", nargs="+")

    @transaction.atomic
    def handle(self, *args, **options):
        with open(options["filepath"][0], newline="") as csvfile:
            for row in csv.DictReader(csvfile):
                print(row)
                self._import_conference(row)

    def _import_conference(self, row):
        country = get_country(row["Country"])
        institutions = self._get_hosting_institutions(row, country)
        organizers = self._get_organizers(row)
        start_date, end_date = self._get_dates(row)
        conference = models.Conference.objects.create(
            year=int(row["Year"]),
            theme_title=row["Theme Title"],
            short_title=row["Hosting Institution(s) Location"],
            start_date=start_date,
            end_date=end_date,
            city=row["City"],
            state_province_region=row["State/Province/Region"],
            country=country,
            url=row["URL"],
            references=row["Reference"],
            notes=row["Notes"],
            contributors=row["Contributors of Details"].rstrip(","),
            attendance=row["Attendance"],
            primary_contact=row["Primary Contact"],
        )
        conference.organizers.set(organizers)
        conference.hosting_institutions.set(institutions)
        self._add_series(row, conference)
        print(conference)
        print(organizers)
        print(institutions)

    def _get_hosting_institutions(self, row, country):
        names = row["Hosting Institution(s) Location"]
        if names == "":
            return []
        institutions = []
        for name in names.split(";"):
            institution = models.Institution.objects.get_or_create(name=name)[0]
            if institution.city == "":
                institution.city = row["City"]
                institution.country = country
                institution.save()
            institutions.append(institution)
        return institutions

    def _get_organizers(self, row):
        organizer_names = row["Professional/Regional Organization (if applicable)"]
        if not organizer_names:
            return []
        return [get_organizer(name) for name in organizer_names.split(";")]

    def _get_dates(self, row):
        dates = []
        for field in ("Start Date", "End Date"):
            try:
                dates.append(datetime.datetime.strptime(row[field], "%m/%d/%Y"))
            except Exception:
                dates.append(None)
        return dates

    def _add_series(self, row, conference):
        if row["Recurring Title"] != "":
            for series_string in row["Recurring Title"].split(";"):
                series_parts = series_string.split(" - ")
                abbreviation = series_parts[0]
                number = series_parts[1]
                series = models.ConferenceSeries.objects.get_or_create(
                    abbreviation=abbreviation
                )[0]
                if series.title == "":
                    series.title = abbreviation
                    series.save()
                models.SeriesMembership.objects.create(
                    conference=conference, series=series, number=int(number)
                )
