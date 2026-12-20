from django.db import models
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.contrib.auth.models import User


class ChangeTrackedModel(models.Model):
    last_updated = models.DateTimeField(auto_now=True, db_index=True)
    user_last_updated = models.ForeignKey(
        User,
        null=True,
        on_delete=models.SET_NULL,
        related_name="%(class)ss_last_updated",
    )

    class Meta:
        abstract = True


class TextIndexedModel(models.Model):
    search_text = SearchVectorField(null=True, editable=False)

    class Meta:
        abstract = True
        indexes = [GinIndex(fields=["search_text"])]
