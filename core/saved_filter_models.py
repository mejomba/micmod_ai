"""Private, opt-in saved views; independent of operational business models."""
from django.conf import settings
from django.db import models


class SavedFilter(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    page = models.CharField(max_length=64)
    name = models.CharField(max_length=120)
    schema_version = models.PositiveIntegerField(default=1)
    state = models.JSONField(default=dict)
    is_default = models.BooleanField(default=False)
    is_favorite = models.BooleanField(default=False)
    is_pinned = models.BooleanField(default=False)
    recipients = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=["owner", "page", "name"], name="uf_saved_owner_page_name"),
            models.UniqueConstraint(fields=["owner", "page"], condition=models.Q(is_default=True), name="uf_saved_one_default"),
        ]


class SavedFilterPageState(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    page = models.CharField(max_length=64)
    schema_version = models.PositiveIntegerField(default=1)
    state = models.JSONField(default=dict)
    recent_ids = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        default_permissions = ()
        constraints = [
            models.UniqueConstraint(fields=["owner", "page"], name="uf_saved_one_page_state"),
        ]
