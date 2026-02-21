"""
Models for SocialDistribution API.

CMPUT 404 - Project spec: https://uofa-cmput404.github.io/general/project.html
"""

import uuid

from django.db import models


class Author(models.Model):
    """
    Author model per API spec.

    User story: As an author, I want a consistent identity per node,
    so that URLs to me/my entries are predictable and don't stop working.

    Spec allows: "Entries may be generated a UUID, or ID#, or whatever"
    - Using UUID for stable, unique serial in URLs.
    - Serial must not start with http or contain ':' (UUID satisfies this).
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Stable serial for URLs - never changes.",
    )
    displayName = models.CharField(max_length=255, default="")
    github = models.URLField(blank=True, default="")
    profileImage = models.URLField(blank=True, default="")

    class Meta:
        ordering = ["displayName"]

    def __str__(self):
        return self.displayName or str(self.id)
