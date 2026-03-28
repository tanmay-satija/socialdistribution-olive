"""
Models for SocialDistribution API.

CMPUT 404 - Project spec: https://uofa-cmput404.github.io/general/project.html

This file is based on the models from the `vansh-dev` branch, with
additional helpers/choices added to support image entries for user
stories #12, #13, and #14.
"""

import uuid

from django.conf import settings
from django.db import models


class Node(models.Model):
    """
    Registered remote node for inter-node communication (Part 3+).

    Each entry represents a peer node that this server can communicate with.
    The admin configures these via the admin panel with HTTP Basic auth
    credentials so that our node can call their API and vice-versa.
    """

    host = models.URLField(
        unique=True,
        help_text="Base API URL of the remote node, e.g. https://other-node.herokuapp.com/api/",
    )
    display_name = models.CharField(max_length=255, blank=True, default="")
    username = models.CharField(
        max_length=255,
        help_text="HTTP Basic auth username our node uses when calling the remote API.",
    )
    password = models.CharField(
        max_length=255,
        help_text="HTTP Basic auth password our node uses when calling the remote API.",
    )
    our_username = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Username the remote node uses when calling OUR API (for inbound auth).",
    )
    our_password = models.CharField(
        max_length=255,
        blank=True,
        default="",
        help_text="Password the remote node uses when calling OUR API (for inbound auth).",
    )
    is_active = models.BooleanField(default=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["display_name", "host"]

    def __str__(self):
        return self.display_name or self.host


class Author(models.Model):
    """
    Author model per API spec.

    User story: As an author, I want a consistent identity per node,
    so that URLs to me/my entries are predictable and don't stop working.
    User story: As an author, I want to be able to edit my profile.

    Remote authors (US 6.2) have user=None and a remote_fqid pointing to
    their canonical URL on the origin node.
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
    host = models.CharField(max_length=255, blank=True, default="")
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="author_profile",
        help_text="Linked user can edit this profile via web.",
    )
    remote_fqid = models.URLField(
        blank=True,
        default="",
        help_text="Fully-qualified ID on the remote node (empty for local authors).",
    )

    class Meta:
        ordering = ["displayName"]
        indexes = [
            models.Index(fields=["displayName"], name="author_display_name_idx"),
        ]

    def __str__(self):
        return self.displayName or str(self.id)

    @property
    def is_remote(self):
        return bool(self.remote_fqid)


class Entry(models.Model):
    """
    Entry (post) model per API spec.

    User story: As an author, I want my profile page to show my public entries
    (most recent first), so they can decide if they want to follow me.
    User stories #12, #13, #14 extend this with CommonMark, plain text, and
    image entries.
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
    # Extra content types for user story #14 (image entries)
    CONTENT_IMAGE_PNG = "image/png;base64"
    CONTENT_IMAGE_JPEG = "image/jpeg;base64"
    CONTENT_APPLICATION_BASE64 = "application/base64"
    CONTENT_CHOICES = [
        (CONTENT_PLAIN, "text/plain"),
        (CONTENT_MARKDOWN, "text/markdown"),
        (CONTENT_IMAGE_PNG, "image/png;base64"),
        (CONTENT_IMAGE_JPEG, "image/jpeg;base64"),
        (CONTENT_APPLICATION_BASE64, "application/base64"),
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
    github_event_id = models.BigIntegerField(
        null=True,
        blank=True,
        unique=True,
        help_text="GitHub event ID for deduplication when importing from GitHub (US 1.4).",
    )
    remote_fqid = models.URLField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Canonical fully-qualified ID on the remote node (null for local entries).",
    )

    class Meta:
        ordering = ["-published"]
        verbose_name_plural = "entries"
        # Match the entry listing patterns used by the public timeline, profile,
        # and stream queries in Part 2.
        indexes = [
            models.Index(fields=["visibility", "published"], name="entry_vis_pub_idx"),
            models.Index(fields=["author", "published"], name="entry_author_pub_idx"),
            models.Index(
                fields=["author", "visibility", "published"],
                name="entry_author_vis_pub_idx",
            ),
        ]

    def __str__(self):
        return self.title or str(self.id)

    @property
    def is_image(self) -> bool:
        """
        Helper used by image endpoint and templates.

        Image entries are those whose contentType is an image/* or generic
        base64 blob (application/base64).
        """
        return self.contentType.startswith("image/") or self.contentType == self.CONTENT_APPLICATION_BASE64


class Comment(models.Model):
    """
    Comment on an entry.

    US 7.1: As an author, I want to comment on entries that I can access, so I
    can make a witty reply.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    author = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    entry = models.ForeignKey(
        Entry,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    comment = models.TextField()
    contentType = models.CharField(
        max_length=50,
        default=Entry.CONTENT_PLAIN,
    )
    published = models.DateTimeField(auto_now_add=True)
    remote_fqid = models.URLField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Canonical fully-qualified ID on the remote node (null for local comments).",
    )

    class Meta:
        ordering = ["-published"]
        indexes = [
            models.Index(fields=["entry", "published"], name="comment_entry_pub_idx"),
        ]

    def __str__(self):
        return f"Comment by {self.author} on {self.entry}"


class Like(models.Model):
    """
    Like on an entry.

    US 7.2: As an author, I want to like entries that I can access.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    author = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    entry = models.ForeignKey(
        Entry,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    published = models.DateTimeField(auto_now_add=True)
    remote_fqid = models.URLField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Canonical fully-qualified ID on the remote node (null for local likes).",
    )

    class Meta:
        unique_together = ("author", "entry")
        ordering = ["-published"]
        indexes = [
            models.Index(fields=["entry", "published"], name="like_entry_pub_idx"),
        ]

    def __str__(self):
        return f"{self.author} likes {self.entry}"


class CommentLike(models.Model):
    """
    Like on a comment.

    US 7.3: As an author, I want to like comments that I can access.
    """

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    author = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="comment_likes",
    )
    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    published = models.DateTimeField(auto_now_add=True)
    remote_fqid = models.URLField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Canonical fully-qualified ID on the remote node (null for local comment likes).",
    )

    class Meta:
        unique_together = ("author", "comment")
        ordering = ["-published"]
        indexes = [
            models.Index(fields=["comment", "published"], name="commentlike_pub_idx"),
        ]

    def __str__(self):
        return f"{self.author} likes comment {self.comment_id}"


class Follow(models.Model):
    """
    Follow relationship: follower follows following.

    US 6.1: As an author, I want to follow local authors, so that I can
    see their entries.

    For local follows this is created directly. For remote follows (Part 3+)
    the follower field will store the remote author's FQID.
    """

    follower = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="following_set",
        help_text="The author who is following.",
    )
    following = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="follower_set",
        help_text="The author being followed.",
    )
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("follower", "following")
        ordering = ["-created"]
        indexes = [
            models.Index(fields=["follower", "created"], name="follow_follower_idx"),
            models.Index(fields=["following", "created"], name="follow_following_idx"),
        ]

    def __str__(self):
        return f"{self.follower} → {self.following}"


class FollowRequest(models.Model):
    """
    Pending follow request: actor wants to follow object.

    US 6.3: As an author, I want to be able to approve or deny other authors
    following me, so that I don't get followed by people I don't like.

    The target author (object) must approve before a Follow is created.
    """

    STATUS_PENDING = "PENDING"
    STATUS_ACCEPTED = "ACCEPTED"
    STATUS_DENIED = "DENIED"
    STATUS_UNFOLLOWED = "UNFOLLOWED"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_ACCEPTED, "Accepted"),
        (STATUS_DENIED, "Denied"),
        (STATUS_UNFOLLOWED, "Unfollowed"),
    ]

    actor = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="sent_follow_requests",
        help_text="The author who wants to follow.",
    )
    object = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="received_follow_requests",
        help_text="The author being requested to follow.",
    )
    status = models.CharField(
        max_length=10,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("actor", "object")
        ordering = ["-created"]
        indexes = [
            models.Index(
                fields=["object", "status", "created"],
                name="followreq_object_idx",
            ),
        ]

    def __str__(self):
        return f"{self.actor} → {self.object} ({self.status})"


class InboxItem(models.Model):
    """
    Persisted record of an object delivered to a specific author's inbox.

    This keeps a recipient-specific audit trail even after the payload has
    been materialized into the global Entry/Comment/Like tables.
    """

    TYPE_FOLLOW = "follow"
    TYPE_COMMENT = "comment"
    TYPE_LIKE = "like"
    TYPE_ENTRY = "entry"
    TYPE_CHOICES = [
        (TYPE_FOLLOW, "Follow"),
        (TYPE_COMMENT, "Comment"),
        (TYPE_LIKE, "Like"),
        (TYPE_ENTRY, "Entry"),
    ]

    recipient = models.ForeignKey(
        Author,
        on_delete=models.CASCADE,
        related_name="inbox_items",
        help_text="The local author whose inbox received this object.",
    )
    sender = models.ForeignKey(
        Author,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_inbox_items",
        help_text="Best-effort actor/sender resolved from the payload.",
    )
    item_type = models.CharField(
        max_length=20,
        choices=TYPE_CHOICES,
    )
    item_id = models.CharField(
        max_length=1024,
        blank=True,
        default="",
        db_index=True,
        help_text="Stable dedupe key derived from payload identity or payload contents.",
    )
    summary = models.TextField(blank=True, default="")
    raw_payload = models.JSONField(default=dict, blank=True)
    entry = models.ForeignKey(
        Entry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inbox_items",
    )
    comment = models.ForeignKey(
        Comment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inbox_items",
    )
    like = models.ForeignKey(
        Like,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inbox_items",
    )
    comment_like = models.ForeignKey(
        CommentLike,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inbox_items",
    )
    follow_request = models.ForeignKey(
        FollowRequest,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inbox_items",
    )
    received = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-received"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "item_type", "item_id"],
                condition=models.Q(item_id__gt=""),
                name="inboxitem_recipient_type_item_id_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=["recipient", "received"], name="inbox_recipient_recv_idx"),
        ]

    def __str__(self):
        return f"{self.recipient} received {self.item_type} ({self.item_id or self.pk})"


def are_friends(author_a, author_b):
    """
    US 6.6: Two authors are friends iff they mutually follow each other
    (both follow requests were approved, so both Follow records exist).
    """
    if author_a is None or author_b is None:
        return False
    if author_a.pk == author_b.pk:
        return False
    return (
        Follow.objects.filter(follower=author_a, following=author_b).exists()
        and Follow.objects.filter(follower=author_b, following=author_a).exists()
    )
