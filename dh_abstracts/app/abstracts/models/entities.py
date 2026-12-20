from django.db import models, DatabaseError, transaction
from django.db.models import Count, OuterRef, Subquery
from django.urls import reverse
from django.contrib.auth.models import User
from filer.fields.file import FilerFileField
from os.path import basename
from glob import glob
from lxml import etree
import html
import re
import copy

from .base import ChangeTrackedModel

_TEI_NS = "{http://www.tei-c.org/ns/1.0}"


def _project_tei_header(header):
    elements = [child for child in header if isinstance(child.tag, str)]
    if not elements or elements[-1].tag != f"{_TEI_NS}profileDesc":
        return
    for extension in elements[1:-1]:
        if extension.tag == f"{_TEI_NS}TEI":
            continue
        previous = extension.getprevious()
        if previous is not None:
            previous.tail = (previous.tail or "") + (extension.tail or "")
        header.remove(extension)


def _tei_validation_tree(xml):
    """Validate known header elements without changing the imported XML."""
    validation_xml = copy.deepcopy(xml)
    for tei in validation_xml.iter(f"{_TEI_NS}TEI"):
        header = tei.find(f"{_TEI_NS}teiHeader")
        if header is not None:
            _project_tei_header(header)
    return validation_xml


class ConferenceSeries(models.Model):
    model_description = "A formalized series of multiple events, such as an annual conference or recurring symposium"
    title = models.CharField(max_length=200, unique=True, help_text="Full name")
    abbreviation = models.CharField(
        max_length=100, unique=True, help_text="Display abbreviation"
    )
    notes = models.TextField(
        blank=True,
        null=False,
        default="",
        help_text="Discursive notes, generally concerning the history of this series",
    )

    @property
    def all_organizers(self):
        return Organizer.objects.filter(conferences_organized__series=self).distinct()

    def __str__(self):
        if self.abbreviation != "":
            return self.abbreviation
        else:
            return self.title

    def get_absolute_url(self):
        return reverse("conference_series_detail", kwargs={"pk": self.pk})

    class Meta:
        ordering = ["abbreviation"]


class Conference(models.Model):
    ENTRY_STATUS = (
        ("n", "Not started"),
        ("i", "Incomplete"),
        ("r", "Needs review"),
        ("c", "Complete"),
    )

    model_description = "A scholarly event with organized presentations, such as a conference, symposium, or workshop."
    year = models.PositiveIntegerField(help_text="Year the conference was held")
    short_title = models.CharField(
        max_length=200,
        blank=True,
        help_text="A location-based short title for the conference",
    )
    series = models.ManyToManyField(
        ConferenceSeries,
        through="SeriesMembership",
        through_fields=("conference", "series"),
        related_name="conferences",
        blank=True,
        help_text="Conference series which this event belongs to",
    )
    notes = models.TextField(
        max_length=200000,
        blank=True,
        null=False,
        default="",
        help_text="Further descriptive information",
    )
    url = models.URLField(
        max_length=500,
        blank=True,
        verbose_name="URL",
        help_text="Public URL for the conference and/or conference program",
    )
    theme_title = models.CharField(
        max_length=1000,
        blank=True,
        null=False,
        default="",
        help_text="Optional thematic title (e.g. 'Big Tent Digital Humanities')",
    )
    start_date = models.DateField(null=True, blank=True, help_text="YYYY-MM-DD")
    end_date = models.DateField(null=True, blank=True, help_text="YYYY-MM-DD")
    city = models.CharField(
        max_length=1000,
        blank=True,
        null=False,
        default="",
        help_text="City where the conference took place",
    )
    hosting_institutions = models.ManyToManyField(
        "Institution",
        related_name="conferences",
        blank=True,
        help_text="Institutions that organized the conference",
    )
    state_province_region = models.CharField(
        max_length=1000,
        blank=True,
        null=False,
        default="",
        verbose_name="State / Province / Region",
        help_text="State, province, or region where the conference was held",
    )
    country = models.ForeignKey(
        "Country",
        related_name="conferences",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    references = models.TextField(
        max_length=20000,
        blank=True,
        default="",
        help_text="Citations to conference proceedings",
    )
    contributors = models.TextField(
        max_length=20000,
        blank=True,
        default="",
        help_text="Individuals or organizations who contributed data about this conference",
    )
    attendance = models.TextField(
        max_length=20000,
        blank=True,
        default="",
        help_text="Summary information about conference attendance, with source links",
    )
    entry_status = models.CharField(
        max_length=1,
        default="n",
        choices=ENTRY_STATUS,
        blank=False,
        null=False,
        help_text="Have all the abstracts for this conference been entered?",
        db_index=True,
    )
    editing_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text="User who has currently checked out this conference for data entry",
    )
    program_available = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name="Program available?",
        help_text="Is a program for this conference available in some format for editors to input?",
    )
    abstracts_available = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name="Abstracts available?",
        help_text="Are the abstracts for this conference available in some format for editors to input?",
    )
    search_text = models.CharField(
        blank=True,
        max_length=20000,
        help_text="Any searchable text that should lead to this conference",
    )

    class Meta:
        ordering = ["-year"]

    @property
    def public_works(self):
        return self.works.all()

    def public_authors(self):
        from .authorship import Author

        return (
            Author.objects.filter(authorships__work__in=self.public_works)
            .distinct()
            .count()
        )

    def save(self, *args, **kwargs):
        # Save the object to the DB first so that we can filter on many-to-many relations
        super().save(*args, **kwargs)
        hosting_objects = Institution.objects.filter(conferences=self).distinct()
        series_objects = ConferenceSeries.objects.filter(
            conference_memberships__conference=self
        ).distinct()
        organizer_objects = Organizer.objects.filter(
            conferences_organized=self
        ).distinct()
        # Generate the search text string and save again before returning
        new_search_text = " ".join(
            [str(self.year), self.short_title, self.city]
            + [str(hi) for hi in hosting_objects]
            + [" ".join([sr.title, sr.abbreviation]) for sr in series_objects]
            + [" ".join([sr.name, sr.abbreviation]) for sr in organizer_objects]
        )
        self.search_text = new_search_text
        res = super().save(*args, **kwargs)
        return res

    def __str__(self):
        if self.short_title != "":
            return f"{self.year} - {self.short_title}"
        elif self.theme_title != "":
            return f"{self.year} - {self.theme_title}"
        elif self.city != "":
            try:
                return f"{self.year} - {self.city} - {self.series.first().title}"
            except:
                try:
                    return f"{self.year} - {self.city} - {self.hosting_institutions.first().name}"
                except:
                    return f"{self.year} - {self.city}"
        else:
            try:
                return f"{self.year} - {self.hosting_institutions.first().name}"
            except:
                return f"{self.year} - {self.series.first().title}"

    def get_absolute_url(self):
        return reverse("conference_edit", kwargs={"pk": self.pk})

    def import_xml_directory(self, dirpath):
        all_files = glob(f"{dirpath}/**/*.xml", recursive=True)
        successful_files = []
        failed_files = []
        try:
            # Run the entire loop inside a transaction block, catching per-file errors as they happen. At the end of the loop, if there are any failed files, raise an exception that will roll back all of the imports
            with transaction.atomic():
                for filepath in all_files:
                    try:
                        self.import_xml_file(filepath)
                        successful_files.append(filepath)
                    except Exception as e:
                        failed_files.append({"filepath": filepath, "error": repr(e)})
                        continue
                if len(failed_files) > 0:
                    raise DatabaseError("Errors found. Rolling back all files")
        except:
            pass
        finally:
            return {"successful_files": successful_files, "failed_files": failed_files}

    def import_xml_file(self, filepath):
        from .collections import Keyword, Language, Topic, WorkType
        from .works import Work

        fn = FileImport.objects.get_or_create(path=filepath)
        attempt = FileImportTries(file_name=fn[0], conference=self)
        attempt.save()
        xml = etree.parse(filepath)
        xmlschema = etree.XMLSchema(
            etree.parse("abstracts/static/tei/schema/dh_tei.xsd")
        )
        ns = {"tei": "http://www.tei-c.org/ns/1.0"}
        xmlschema.assertValid(_tei_validation_tree(xml))

        work_type = xml.xpath(
            "//tei:keywords[@n='category']/tei:term/text()", namespaces=ns
        )
        if len(work_type) == 0:
            raise Exception("Worktype not given as <keyword type='category'>")
        work_type = work_type[0].lower()
        # titles + subtitles will result in multiple possible title nodes. We just concatenate them here.
        work_title = " ".join(
            xml.xpath("//tei:titleStmt//tei:title/text()", namespaces=ns)
        ).strip()
        work_full_text = html.unescape(
            etree.tostring(
                xml.xpath("/tei:TEI/tei:text", namespaces=ns)[0], pretty_print=True
            ).decode("utf-8")
        )
        keywords = xml.xpath(
            "//tei:keywords[@n='keywords']/tei:term/text()", namespaces=ns
        )
        topics = xml.xpath(
            "//tei:keywords[@n='topics']/tei:term/text()",
            namespaces=ns,
        )
        language_code = xml.xpath("/tei:TEI/tei:text/@xml:lang", namespaces=ns)
        if len(language_code) == 0:
            raise Exception("<text> element does not have a 'lang' attribute")
        language = Language.objects.get(code=language_code[0])

        new_work = Work.objects.get_or_create(
            conference=self,
            title=work_title,
            work_type=WorkType.objects.get_or_create(title=work_type)[0],
            full_text=work_full_text,
            full_text_type="xml",
        )[0]

        new_work.languages.add(language)

        for kw in keywords:
            for kkw in re.split("[;,]", kw):
                target_kw = Keyword.objects.get_or_create(title=kkw.strip().lower())
                attempt.add_get_or_create_response(target_kw)
                new_work.keywords.add(target_kw[0])

        for tp in topics:
            for ttp in re.split("[;,]", tp):
                target_tp = Topic.objects.get_or_create(title=ttp.lower())
                attempt.add_get_or_create_response(target_tp)
                new_work.topics.add(target_tp[0])

        self._import_xml_authors(xml, ns, attempt, new_work)
        return filepath

    def _import_xml_authors(self, xml, ns, attempt, new_work):
        from .authorship import Authorship

        authors = xml.xpath(
            "/tei:TEI/tei:teiHeader/tei:fileDesc/tei:titleStmt/tei:author",
            namespaces=ns,
        )
        for author_idx in range(len(authors)):
            target_app, target_author = self._get_xml_author(xml, ns, attempt, author_idx)
            affiliations = self._import_xml_affiliations(xml, ns, attempt, author_idx)
            authorship = Authorship.objects.get_or_create(
                work=new_work,
                author=target_author,
                appellation=target_app,
                authorship_order=author_idx + 1,
            )
            attempt.add_get_or_create_response(authorship)
            for affiliation in affiliations:
                authorship[0].affiliations.add(affiliation)

    def _get_xml_author(self, xml, ns, attempt, author_idx):
        from .attributes import Appellation
        from .authorship import Author

        author_path = (
            "/tei:TEI/tei:teiHeader/tei:fileDesc/tei:titleStmt/"
            f"tei:author[{author_idx + 1}]"
        )
        first_name = xml.xpath(
            f"{author_path}/tei:persName/tei:forename/text()", namespaces=ns
        )
        last_name = xml.xpath(
            f"{author_path}/tei:persName/tei:surname/text()", namespaces=ns
        )
        first_name = first_name[0] if first_name else ""
        last_name = last_name[0] if last_name else ""

        target_app = Appellation.objects.get_or_create(
            first_name=first_name, last_name=last_name
        )
        attempt.add_get_or_create_response(target_app)
        target_app = target_app[0]
        target_author = Author.objects.filter(appellations=target_app).distinct().first()
        if target_author is None:
            target_author = Author()
            target_author.save()
        attempt.add_create_response(target_author)
        return target_app, target_author

    def _import_xml_affiliations(self, xml, ns, attempt, author_idx):
        from .attributes import Affiliation

        author_path = (
            "/tei:TEI/tei:teiHeader/tei:fileDesc/tei:titleStmt/"
            f"tei:author[{author_idx + 1}]/tei:affiliation"
        )
        affiliation_nodes = xml.xpath(author_path, namespaces=ns)
        affiliations = []
        for aff_idx in range(len(affiliation_nodes)):
            affiliation_path = f"{author_path}[{aff_idx + 1}]"
            affiliation_name = xml.xpath(
                f"{affiliation_path}/tei:orgName/tei:name[@type='sub']/text()",
                namespaces=ns,
            )
            institution_name = xml.xpath(
                f"{affiliation_path}/tei:orgName/tei:name[@type='main']/text()",
                namespaces=ns,
            )
            department = affiliation_name[0] if affiliation_name else ""
            institution_name = institution_name[0] if institution_name else ""
            institution = Institution.objects.filter(
                name__icontains=institution_name
            ).first()
            if institution is None:
                institution = self._create_xml_institution(
                    xml, ns, attempt, affiliation_path, institution_name
                )
            affiliation = Affiliation.objects.get_or_create(
                department=department, institution=institution
            )
            attempt.add_get_or_create_response(affiliation)
            affiliations.append(affiliation[0])
        return affiliations

    def _create_xml_institution(
        self, xml, ns, attempt, affiliation_path, institution_name
    ):
        city_name = xml.xpath(f"{affiliation_path}/tei:district/text()", namespaces=ns)
        country_name = xml.xpath(
            f"{affiliation_path}/tei:country/text()", namespaces=ns
        )
        city_name = city_name[0] if city_name else ""
        country_name = country_name[0] if country_name else ""
        country = (
            Country.objects.filter(names__name=country_name)
            .annotate(n_institutions=Count("institutions", distinct=True))
            .order_by("-n_institutions")
            .first()
        )
        institution = Institution.objects.get_or_create(
            name=institution_name, city=city_name, country=country
        )
        attempt.add_get_or_create_response(institution)
        return institution[0]


class ConferenceDocument(models.Model):
    document = FilerFileField(
        null=True,
        blank=True,
        related_name="document_conference",
        on_delete=models.CASCADE,
    )
    conference = models.ForeignKey(
        Conference, on_delete=models.CASCADE, related_name="documents"
    )

    @property
    def basename(self):
        try:
            return basename(self.document.file.name)
        except:
            return "File not found"

    @property
    def url(self):
        return self.document.url

    @property
    def size(self):
        try:
            return self.document.file.size
        except:
            return "File not found"


class Organizer(ChangeTrackedModel):
    model_description = "An organizer of academic events, such as a scholarly association or academic center."
    name = models.CharField(max_length=200, unique=True)
    abbreviation = models.CharField(max_length=100, unique=True)
    conferences_organized = models.ManyToManyField(
        Conference, related_name="organizers", blank=True
    )
    notes = models.TextField(blank=True)
    url = models.URLField(blank=True, max_length=100)

    def __str__(self):
        if self.abbreviation:
            return self.abbreviation
        else:
            return self.name

    class Meta:
        ordering = ["abbreviation"]


class SeriesMembership(models.Model):
    model_description = "Many-to-many relationships between conferences and the (potentially) multiple series they belong to."
    series = models.ForeignKey(
        ConferenceSeries,
        on_delete=models.CASCADE,
        related_name="conference_memberships",
    )
    conference = models.ForeignKey(
        Conference, on_delete=models.CASCADE, related_name="series_memberships"
    )
    number = models.IntegerField(
        blank=True, null=True, help_text="Order of this conference within this series."
    )

    class Meta:
        ordering = ["-conference__year"]
        unique_together = (("series", "conference"),)

    def __str__(self):
        return f"{self.series.title} - {self.conference}"


class Country(models.Model):
    model_description = "A controlled vocabulary of countries"
    tgn_id = models.URLField(
        max_length=100,
        unique=True,
        help_text="Canonical ID in the Getty Thesaurus of Geographic Names",
    )
    pref_name = models.CharField(
        max_length=300,
        db_index=True,
        help_text="Preferred label for the country sourced from the Getty TGN",
    )

    def __str__(self):
        return self.pref_name

    def merge(self, target):
        affected_institutions = Institution.objects.filter(country=self)

        # If changing one of those affected countries to the new one would create an Institution that already exists, then merge that institution into the existing one

        merges = []
        for inst in affected_institutions:
            if Institution.objects.filter(name=inst.name, country=target).exists():
                merges.append(inst.merge(target))
            # Otherwise just reassign the country
            else:
                inst.country = target
                inst.save()

        merges.append(self.delete())
        return merges

    class Meta:
        ordering = ["pref_name"]


class CountryLabel(models.Model):
    name = models.CharField(max_length=300, db_index=True)
    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name="names")

    def __str__(self):
        return self.name


class Institution(ChangeTrackedModel):
    model_description = "Institutions such as universities or research centers, with which authors may be affiliated."
    name = models.CharField(max_length=500, help_text="Institution name")
    city = models.CharField(
        max_length=100,
        blank=True,
        null=False,
        default="",
        help_text="City where the institution is located",
    )
    state_province_region = models.CharField(
        max_length=1000,
        blank=True,
        null=False,
        default="",
        verbose_name="State / Province / Region",
        help_text="State, province, or region where the institution is located",
    )
    country = models.ForeignKey(
        Country,
        on_delete=models.SET_NULL,
        blank=True,
        null=True,
        related_name="institutions",
        help_text="Country where the institution is located",
    )

    class Meta:
        unique_together = (("name", "country"),)
        ordering = ["name"]

    def __str__(self):
        return self.name

    def merge(self, target):
        from .attributes import Affiliation
        from .authorship import Authorship

        affected_affiliations = Affiliation.objects.filter(institution=self)
        affected_conferences = Conference.objects.filter(hosting_institutions=self)

        # If changing one of those affect afiliations to the new institution would create an affiliation that already exists, then reassign those authorships to the already-existing affiliation
        results = {"update_results": affected_affiliations.count()}
        for aff in affected_affiliations:
            if Affiliation.objects.filter(
                department=aff.department, institution=target
            ).exists():
                replacement_aff = Affiliation.objects.get(
                    department=aff.department, institution=target
                )

                for affected_auth in Authorship.objects.filter(affiliations=aff).all():
                    affected_auth.affiliations.remove(aff)
                    affected_auth.affiliations.add(replacement_aff)
                # Otherwise, we can just reassign the institution
            else:
                aff.institution = target
                aff.save()
        for conf in affected_conferences:
            conf.hosting_institutions.remove(self)
            conf.hosting_institutions.add(target)
            conf.save()

        # Finally, delete the old institution
        self.delete()
        return results

    @property
    def public_affiliated_authors(self):
        from .authorship import Author

        return (
            Author.objects.filter(authorships__affiliations__institution=self)
            .annotate(n_works=Count("works"))
            .distinct()
            .order_by("-n_works")
        )

    @property
    def affiliated_authors(self):
        from .authorship import Author, Authorship

        all_author_works = (
            Authorship.objects.filter(author=OuterRef("pk"))
            .order_by()
            .values("author")
            .annotate(total=Count("work", distinct=True))
            .values("total")[:1]
        )
        return (
            Author.objects.filter(authorships__affiliations__institution=self)
            .annotate(
                n_works=Count("works"),
                all_works_count=Subquery(all_author_works),
            )
            .distinct()
            .order_by("-n_works")
        )


class FileImport(models.Model):
    path = models.CharField(max_length=200, unique=True)

    def __str__(self):
        return self.path


class FileImportTries(models.Model):
    started = models.DateTimeField(auto_now_add=True)
    file_name = models.ForeignKey(FileImport, on_delete=models.CASCADE)
    conference = models.ForeignKey(Conference, on_delete=models.CASCADE)

    def __str__(self):
        return f"{self.file_name} - {self.started}"

    def add_message(self, message, addition_type, warning=False):
        FileImportMessgaes.objects.create(
            attempt=self, message=message, addition_type=addition_type, warning=warning
        )

    def add_create_response(self, create_response):
        self.add_message(
            message=f"Created new {type(create_response)} {create_response}",
            addition_type="new",
        )

    def add_get_or_create_response(self, get_or_create_response):
        actual = get_or_create_response[0]

        if get_or_create_response[1]:
            self.add_message(
                message=f"Created new {type(actual)} {actual}",
                addition_type="new",
            )
        else:
            self.add_message(
                message=f"Matched with {type(actual)} {actual}",
                addition_type="mat",
            )


class FileImportMessgaes(models.Model):
    attempt = models.ForeignKey(FileImportTries, on_delete=models.CASCADE)
    message = models.CharField(max_length=10000)
    addition_type = models.CharField(
        choices=(("mat", "matched existing"), ("new", "newly created"), ("non", "NA")),
        max_length=3,
        default="non",
    )
    warning = models.BooleanField(default=False)

    def __str__(self):
        return self.message
