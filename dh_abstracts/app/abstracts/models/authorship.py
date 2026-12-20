from django.db import models
from django.db.models import Max
from django.urls import reverse
from django.contrib.sites.models import Site
from django.contrib.redirects.models import Redirect
from .base import ChangeTrackedModel
from .attributes import Affiliation, Appellation
from .works import Work


class Author(ChangeTrackedModel):
    model_description = "A person who has authored at least one abstract in this database. All attributes of the author are established in the context of a given work, so authors have no inherent/immutable attributes beyond this unique identifier."
    works = models.ManyToManyField(
        Work,
        through="Authorship",
        through_fields=("author", "work"),
        related_name="authors",
    )
    appellations = models.ManyToManyField(
        Appellation,
        through="Authorship",
        through_fields=("author", "appellation"),
        related_name="authors",
    )
    appellations_index = models.CharField(
        max_length=4000, blank=True, null=False, db_index=True
    )

    def __str__(self):
        pname = self.most_recent_appellation
        if pname is not None:
            return f"{self.pk} - {pname}"
        else:
            return f"{self.pk} - anonymous author"

    def save(self, *args, **kwargs):
        from .attributes import Appellation

        if self.pk is None:
            self.appellations_index = ""
        else:
            all_appellations = (
                Appellation.objects.filter(asserted_by__author=self)
                .values_list("first_name", "last_name")
                .distinct()
            )
            self.appellations_index = " ".join(
                f"{first} {last}" for first, last in all_appellations
            )
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["id"]

    @property
    def all_authorships(self):
        return self.authorships.all()

    @property
    def public_authorships(self):
        return self.authorships.all()

    @property
    def public_works(self):
        from .works import Work

        return Work.objects.filter(authorships__in=self.public_authorships).distinct()

    @property
    def pref_name(self):
        return f"{self.most_recent_appellation}"

    def most_recent_attributes(self, attr):
        """
        Calculate the most recent attribute by annotating attributes based on
        the latest year of the conference in which they were asserted
        """
        every_attr = attr.objects.filter(
            asserted_by__in=self.public_authorships
        ).distinct()

        if len(every_attr) == 0:
            every_attr = attr.objects.filter(
                asserted_by__in=self.all_authorships
            ).distinct()

        if len(every_attr) == 0:
            return attr.objects.none()

        if len(every_attr) == 1:
            return every_attr

        ranked_dates = every_attr.annotate(
            maxyear=Max("asserted_by__work__conference__year")
        ).order_by("-maxyear")

        most_recent_year = max(ranked_dates.values_list("maxyear", flat=True))

        return ranked_dates.filter(maxyear=most_recent_year)

    def most_recent_attribute(self, attr):
        return self.most_recent_attributes(attr).first()

    @property
    def most_recent_appellation(self):
        from .attributes import Appellation

        return self.most_recent_attribute(Appellation)

    @property
    def most_recent_affiliation(self):
        from .attributes import Affiliation

        return self.most_recent_attribute(Affiliation)

    @property
    def most_recent_appellations(self):
        from .attributes import Appellation

        return self.most_recent_attributes(Appellation)

    @property
    def most_recent_affiliations(self):
        from .attributes import Affiliation

        return self.most_recent_attributes(Affiliation)

    def get_absolute_url(self):
        return reverse("author_detail", kwargs={"author_id": self.pk})

    def merge(self, target):
        """
        Reassign all of an author's authorships to a target author. This effectivley merges one Author instance into another.
        """
        results = {}

        # Don't double-assign the target author to a work if they already
        # have an uathorship for it
        update_results = (
            Authorship.objects.filter(author=self)
            .exclude(work__authorships__author=target)
            .update(author=target)
        )

        results["update_results"] = update_results

        # Register a redirect
        Redirect.objects.create(
            site=Site.objects.get_current(),
            old_path=self.get_absolute_url(),
            new_path=target.get_absolute_url(),
        )

        # Force-save the target so that its appellation index gets updated
        target.save()

        # Delete self
        deletion_results = self.delete()[1]
        results["deletions"] = deletion_results
        return results


class Authorship(ChangeTrackedModel):
    model_description = "Each authorship describes the relationship of an author to a given work, establishing the authors' attributes as they gave them in the official program where the work was presented."
    author = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="authorships",
        help_text="The author",
    )
    work = models.ForeignKey(
        Work,
        on_delete=models.CASCADE,
        related_name="authorships",
        help_text="The work authored.",
    )
    authorship_order = models.PositiveSmallIntegerField(
        default=1, help_text="Authorship order (1-based indexing)"
    )
    appellation = models.ForeignKey(
        Appellation,
        on_delete=models.CASCADE,
        related_name="asserted_by",
        help_text="The appellation given by the author when they submitted this particular work.",
    )
    affiliations = models.ManyToManyField(
        Affiliation,
        related_name="asserted_by",
        blank=True,
        help_text="The affiliation(s) given by the author when they submitted this particular work.",
    )

    def __str__(self):
        return f"{self.author} - {self.work}"

    @property
    def has_outdated_appellation(self):
        pref_attrs = self.author.most_recent_appellations.values_list("pk", flat=True)
        given_attrs = self.appellation.pk
        return given_attrs not in pref_attrs

    @property
    def has_outdated_affiliations(self):
        pref_attrs = set(
            self.author.most_recent_affiliations.values_list("pk", flat=True)
        )
        given_attrs = set(self.affiliations.values_list("pk", flat=True))
        return not given_attrs.issubset(pref_attrs)

    class Meta:
        unique_together = ("author", "work")
        ordering = ["authorship_order"]
