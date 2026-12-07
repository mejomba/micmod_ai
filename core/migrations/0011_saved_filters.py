from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0010_pagevisit_is_unique_pagevisit_session_id"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SavedFilter",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("page", models.CharField(max_length=64)),
                ("name", models.CharField(max_length=120)),
                ("schema_version", models.PositiveIntegerField(default=1)),
                ("state", models.JSONField(default=dict)),
                ("is_default", models.BooleanField(default=False)),
                ("is_favorite", models.BooleanField(default=False)),
                ("is_pinned", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="saved_filters", to=settings.AUTH_USER_MODEL)),
                ("recipients", models.ManyToManyField(blank=True, related_name="received_saved_filters", to=settings.AUTH_USER_MODEL)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("owner", "page", "name"), name="uf_saved_owner_page_name"),
                models.UniqueConstraint(fields=("owner", "page"), condition=models.Q(is_default=True), name="uf_saved_one_default"),
            ]},
        ),
        migrations.CreateModel(
            name="SavedFilterPageState",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("page", models.CharField(max_length=64)),
                ("schema_version", models.PositiveIntegerField(default=1)),
                ("state", models.JSONField(default=dict)),
                ("recent_ids", models.JSONField(default=list)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="saved_filter_page_states", to=settings.AUTH_USER_MODEL)),
            ],
            options={"constraints": [
                models.UniqueConstraint(fields=("owner", "page"), name="uf_saved_one_page_state"),
            ]},
        ),
    ]
