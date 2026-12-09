"""Independent calendar registry; not yet consumed by the scheduling engine."""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class CalendarDefinition(models.Model):
    """Stable identity; version allocation uses a persistent high-water mark."""
    code = models.CharField(max_length=100, unique=True, validators=[
        RegexValidator(r'^[a-z][a-z0-9_]*\Z', 'Use a lowercase calendar code.')
    ])
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    last_version = models.PositiveIntegerField(default=0, editable=False)

    def __str__(self):
        return self.code


class CalendarVersion(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PUBLISHED = 'published', 'Published'

    class HolidayMode(models.TextChoices):
        OFFICIAL = 'official', 'Official holiday dataset'
        NONE = 'none', 'No official dataset'

    definition = models.ForeignKey(CalendarDefinition, on_delete=models.PROTECT, related_name='versions')
    version = models.PositiveIntegerField(editable=False)
    name = models.CharField(max_length=200)
    timezone = models.CharField(max_length=64, default='Asia/Tehran')
    working_weekdays = models.JSONField(default=list)
    holiday_mode = models.CharField(max_length=12, choices=HolidayMode.choices, default=HolidayMode.OFFICIAL)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='created_calendar_versions', editable=False)
    published_at = models.DateTimeField(null=True, blank=True, editable=False)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='published_calendar_versions', null=True, blank=True, editable=False)
    description = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['definition', 'version'], name='wf_cal_registry_version'),
            models.CheckConstraint(check=models.Q(version__gt=0), name='wf_cal_registry_version_gt0'),
            models.CheckConstraint(check=models.Q(holiday_mode__in=['official', 'none']), name='wf_cal_registry_mode'),
            models.CheckConstraint(check=(
                models.Q(status='draft', published_at__isnull=True, published_by__isnull=True) |
                models.Q(status='published', published_at__isnull=False, published_by__isnull=False)
            ), name='wf_cal_registry_publication'),
        ]
        permissions = [('publish_schedule_calendar', 'Can publish schedule calendar versions')]

    def __str__(self):
        return f'{self.name} (v{self.version})'

    def clean(self):
        super().clean()
        errors = {}
        try:
            ZoneInfo(self.timezone)
        except (ValueError, TypeError, ZoneInfoNotFoundError):
            errors['timezone'] = 'Invalid IANA timezone.'
        days = self.working_weekdays
        if (not isinstance(days, list) or not days or
                any(type(day) is not int or not 0 <= day <= 6 for day in days) or
                len(set(days)) != len(days)):
            errors['working_weekdays'] = 'Select unique weekdays from 0 through 6.'
        if self.status == self.Status.DRAFT:
            if self.published_at is not None or self.published_by_id is not None:
                errors['status'] = 'Drafts cannot have publication metadata.'
        elif self.status == self.Status.PUBLISHED:
            if self.published_at is None or self.published_by_id is None:
                errors['status'] = 'Publication time and actor are required.'
        else:
            errors['status'] = 'Unknown calendar version status.'
        if errors:
            raise ValidationError(errors)
