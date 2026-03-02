"""
Initial migration for Author and Entry.

This mirrors the schema from the `vansh-dev` branch (migrations 0001-0003),
so that future merges are easier. It also supports image entries by keeping
the same fields while allowing additional contentType values.
"""

import uuid

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Author",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text="Stable serial for URLs - never changes.",
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("displayName", models.CharField(default="", max_length=255)),
                ("github", models.URLField(blank=True, default="")),
                ("profileImage", models.URLField(blank=True, default="")),
                ("description", models.TextField(blank=True, default="")),
                (
                    "user",
                    models.OneToOneField(
                        blank=True,
                        help_text="Linked user can edit this profile via web.",
                        null=True,
                        on_delete=models.SET_NULL,
                        related_name="author_profile",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["displayName"],
            },
        ),
        migrations.CreateModel(
            name="Entry",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("title", models.CharField(default="", max_length=255)),
                ("description", models.CharField(blank=True, default="", max_length=500)),
                (
                    "contentType",
                    models.CharField(
                        choices=[
                            ("text/plain", "text/plain"),
                            ("text/markdown", "text/markdown"),
                            ("image/png;base64", "image/png;base64"),
                            ("image/jpeg;base64", "image/jpeg;base64"),
                            ("application/base64", "application/base64"),
                        ],
                        default="text/plain",
                        max_length=50,
                    ),
                ),
                ("content", models.TextField(default="")),
                ("published", models.DateTimeField(auto_now_add=True)),
                (
                    "visibility",
                    models.CharField(
                        choices=[
                            ("PUBLIC", "Public"),
                            ("UNLISTED", "Unlisted"),
                            ("FRIENDS", "Friends only"),
                            ("DELETED", "Deleted"),
                        ],
                        default="PUBLIC",
                        max_length=20,
                    ),
                ),
                (
                    "author",
                    models.ForeignKey(
                        on_delete=models.CASCADE,
                        related_name="entries",
                        to="api.author",
                    ),
                ),
            ],
            options={
                "ordering": ["-published"],
                "verbose_name_plural": "entries",
            },
        ),
    ]
