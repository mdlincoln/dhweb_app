from django.db import models


class Tag(models.Model):
    title = models.CharField(max_length=100, unique=True, db_index=True)

    def __str__(self):
        return self.title

    def merge(self, target):
        results = {}
        affected_works = self.works.all()
        for w in affected_works:
            target.works.add(w)
        results["update_results"] = affected_works.count()

        # Add the target tag to all the works with the origin tag
        # remove the origin tag
        self.delete()
        return results

    class Meta:
        abstract = True
        ordering = ["title"]


class Keyword(Tag):
    model_description = "Author-supplied keywords describing the content of a work"


class Language(Tag):
    model_description = "Languages in which works are written"
    code = models.CharField(blank=True, null=True, max_length=3, unique=True)


class Topic(Tag):
    model_description = "Conference-specific controlled vocabulary of topics"
    pass


class WorkType(models.Model):
    model_description = (
        "Controlled vocabulary of work types, such as 'paper' or 'keynote'"
    )
    title = models.CharField(max_length=100, unique=True)
    is_parent = models.BooleanField(
        default=False,
        db_index=True,
        help_text="Works of this type are considered multi-paper panels/sessions and may contain 'child' abstracts",
    )

    def __str__(self):
        return self.title

    def merge(self, target):
        results = {}
        affected_works = self.works.all()
        results["update_results"] = affected_works.update(work_type=target)
        self.delete()

        return results

    class Meta:
        ordering = ["title"]


class License(models.Model):
    model_description = "Licenses that may be applicable to full texts"
    title = models.CharField(
        max_length=100, unique=True, help_text="Full title of the license"
    )
    full_text = models.TextField(
        max_length=100_000, help_text="Full text of the license"
    )
    display_abbreviation = models.CharField(
        max_length=100,
        unique=True,
        help_text="A short, identifiable abbreviation of the license",
    )
    url = models.URLField(
        max_length=200,
        blank=True,
        null=True,
        help_text="URL with a full description of the licnese",
    )
    default = models.BooleanField(
        default=False,
        help_text="Make this license the default license applied to any work whose conference has been set to show all full texts.",
    )

    def __str__(self):
        return self.title
