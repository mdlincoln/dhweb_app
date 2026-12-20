from django.db import models

from .entities import Institution


class Attribute(models.Model):
    class Meta:
        abstract = True

    @property
    def is_unused(self):
        return self.asserted_by.count() == 0


class Appellation(Attribute):
    model_description = "A name belonging to an author"
    first_name = models.CharField(
        max_length=100,
        blank=True,
        null=False,
        default="",
        db_index=True,
        help_text="Surname and/or first and middle initials",
    )
    last_name = models.CharField(
        max_length=100,
        blank=True,
        null=False,
        default="",
        db_index=True,
        help_text="Family name",
    )

    def __str__(self):
        return f"{self.first_name} {self.last_name}"

    def merge(self, target):
        from .authorship import Authorship

        merges = []
        merges.append(
            Authorship.objects.filter(appellation=self).update(appellation=target)
        )
        merges.append(self.delete())
        return merges

    class Meta:
        unique_together = (("first_name", "last_name"),)
        ordering = ["last_name", "first_name"]


class Affiliation(Attribute):
    model_description = (
        "A sub-unit of an Institution, such as a center, department, library, etc."
    )
    department = models.CharField(
        max_length=500,
        blank=True,
        null=False,
        default="",
        help_text="The name of a department, center, or other subdivision of a larger institution",
    )
    institution = models.ForeignKey(
        Institution,
        on_delete=models.CASCADE,
        related_name="affiliations",
        help_text="The parent institution for this affiliation",
    )

    class Meta:
        unique_together = (("department", "institution"),)
        ordering = ["institution", "department"]

    def __str__(self):
        if self.department == "":
            return f"{self.institution}"
        else:
            return f"{self.department} - {self.institution}"

    def n_authors(self):
        from .authorship import Author

        return Author.objects.filter(authorships__affiliations=self).distinct().count()

    def merge(self, target):
        # Don't edit authorships where the target affiliaiton is already # present. It'll get deleted eventually.
        from .authorship import Authorship

        affected_authorships = (
            Authorship.objects.filter(affiliations=self)
            .exclude(affiliations=target)
            .all()
        )

        results = {"update_results": affected_authorships.count()}
        for authorship in affected_authorships:
            authorship.affiliations.add(target)
            authorship.save()

        self.delete()
        return results
