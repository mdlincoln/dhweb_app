from django.db import models
from django.urls import reverse
from django.contrib.postgres.search import SearchVector
from .base import ChangeTrackedModel, TextIndexedModel


class Work(TextIndexedModel, ChangeTrackedModel):
    model_description = (
        "A record for a single work such as a paper, keynote, or session."
    )
    FT_TYPE = (("", "-----------"), ("xml", "XML"), ("txt", "plain text"))

    conference = models.ForeignKey(
        "abstracts.Conference",
        on_delete=models.CASCADE,
        related_name="works",
        help_text="The conference where this abstract was submitted/published.",
    )
    title = models.CharField(max_length=500, db_index=True, help_text="Abstract title")
    work_type = models.ForeignKey(
        "abstracts.WorkType",
        blank=False,
        null=True,
        on_delete=models.SET_NULL,
        related_name="works",
        help_text='Abstracts may belong to one type that has been defined by editors based on a survey of all the abstracts in this collection, e.g. "poster", "workshop", "long paper".',
    )
    full_text = models.TextField(
        blank=True,
        null=False,
        default="",
        help_text="Full text content of the abstract, including references, but excluding authorship information.",
    )
    full_text_type = models.CharField(
        max_length=3,
        choices=FT_TYPE,
        blank=True,
        null=False,
        default="",
        help_text="Format of the full text (currently either plain text, or XML)",
    )
    keywords = models.ManyToManyField(
        "abstracts.Keyword",
        related_name="works",
        blank=True,
        help_text="Optional keywords that are supplied by authors during submission. (Matches ANY of the keywords)",
    )
    languages = models.ManyToManyField(
        "abstracts.Language",
        related_name="works",
        blank=True,
        help_text="The language(s) of the text of an abstract (not to be confused with e.g. 'English' as a keyword, where the topic of the abstract concerns English.)  (Matches ANY of the languages)",
    )
    topics = models.ManyToManyField(
        "abstracts.Topic",
        related_name="works",
        blank=True,
        help_text="Optional topics from a conference-specific controlled vocabulary. (Matches ANY of the topics)",
    )
    full_text_license = models.ForeignKey(
        "abstracts.License",
        blank=True,
        null=True,
        on_delete=models.SET_NULL,
        help_text="License of this full text, when known",
    )
    url = models.URLField(
        blank=True,
        null=False,
        max_length=500,
        help_text="URL where the full text of this specific abstract can be freely accessed",
    )
    parent_session = models.ForeignKey(
        "Work",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="session_papers",
        help_text="If this work was part of a multi-paper organized session, this is the entry for the parent session",
    )

    def get_absolute_url(self):
        return reverse("work_detail", kwargs={"work_id": self.id})

    @property
    def display_title(self):
        if len(self.title) > 75:
            return self.title[:75] + "..."
        else:
            return self.title

    def __str__(self):
        return self.display_title

    def save(self, *args, **kwargs):
        res = super().save(*args, **kwargs)
        # Update the search index
        Work.objects.filter(id=self.id).update(
            search_text=SearchVector("title", weight="A")
            + SearchVector("full_text", weight="B")
        )
        return res

    class Meta(TextIndexedModel.Meta):
        ordering = ["title"]
