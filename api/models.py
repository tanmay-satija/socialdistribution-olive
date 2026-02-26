"""
Models for SocialDistribution API.

CMPUT 404 - Project spec: https://uofa-cmput404.github.io/general/project.html
"""

import uuid

from django.conf import settings
from django.db import models


class Author(models.Model):
    """
    Author model per API spec.

    User story: As an author, I want a consistent identity per node,
    so that URLs to me/my entries are predictable and don't stop working.
    User story: As an author, I want to be able to edit my profile.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Stable serial for URLs - never changes.",
    )
    displayName = models.CharField(max_length=255, default="")
    description = models.TextField(blank=True, default="")
    github = models.URLField(blank=True, default="")
    profileImage = models.URLField(blank=True, default="")
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="author_profile",
        help_text="Linked user can edit this profile via web.",
    )

    class Meta:
        ordering = ["displayName"]

    def __str__(self):
        return self.displayName or str(self.id)


class Entry(models.Model):
    """
    Entry (post) model per API spec.

    User story: As an author, I want my profile page to show my public entries
    (most recent first), so they can decide if they want to follow me.
    """

    VISIBILITY_PUBLIC = "PUBLIC"
    VISIBILITY_UNLISTED = "UNLISTED"
    VISIBILITY_FRIENDS = "FRIENDS"
    VISIBILITY_DELETED = "DELETED"
    VISIBILITY_CHOICES = [
        (VISIBILITY_PUBLIC, "Public"),
        (VISIBILITY_UNLISTED, "Unlisted"),
        (VISIBILITY_FRIENDS, "Friends only"),
        (VISIBILITY_DELETED, "Deleted"),
    ]

    CONTENT_PLAIN = "text/plain"
    CONTENT_MARKDOWN = "text/markdown"
    CONTENT_CHOICES = [
        (CONTENT_PLAIN, "text/plain"),
        (CONTENT_MARKDOWN, "text/markdown"),
    ]

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    author = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="entries",
    )
    title = models.CharField(max_length=255, default="")
    description = models.CharField(max_length=500, blank=True, default="")
    contentType = models.CharField(
        max_length=50,
        choices=CONTENT_CHOICES,
        default=CONTENT_PLAIN,
    )
    content = models.TextField(default="")
    published = models.DateTimeField(auto_now_add=True)
    visibility = models.CharField(
        max_length=20,
        choices=VISIBILITY_CHOICES,
        default=VISIBILITY_PUBLIC,
    )

    class Meta:
        ordering = ["-published"]
        verbose_name_plural = "entries"

    def __str__(self):
        return self.title or str(self.id)
