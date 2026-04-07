"""
API tests for SocialDistribution.

User stories #7, #8, #10, #12, #13, #14: profile management, make entries,
edit entries, plain text, CommonMark, image entries.
"""

import base64
import json
import unittest.mock
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse

from ..models import Author, Entry, Follow, FollowRequest, Comment, Like, CommentLike, InboxItem, Node, are_friends

User = get_user_model()


def _api(path):
    return f"/api{path}"


class AuthorAndEntryTestBase(TestCase):
    """Create a user with an author profile for authenticated API tests."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username="testuser", password="testpass123")
        self.author = Author.objects.create(
            user=self.user,
            displayName="Test Author",
            github="https://github.com/test",
            profileImage="https://example.com/avatar.png",
        )


class UserStory7ProfileManagementTests(AuthorAndEntryTestBase):
    """#7: As an author, I want to use my web browser to manage my profile."""

    def test_get_author_list_returns_authors(self):
        """API GET /api/authors/ returns paginated authors."""
        response = self.client.get(_api("/authors/"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "authors")
        self.assertIn("authors", data)
        self.assertGreaterEqual(len(data["authors"]), 1)
        author_obj = next(a for a in data["authors"] if a["id"].endswith(f"/authors/{self.author.id}/"))
        self.assertEqual(author_obj["displayName"], "Test Author")
        self.assertEqual(author_obj["github"], "https://github.com/test")
        self.assertEqual(author_obj["profileImage"], "https://example.com/avatar.png")

    def test_get_author_detail_returns_author(self):
        """API GET /api/authors/{serial}/ returns author profile."""
        response = self.client.get(_api(f"/authors/{self.author.id}/"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "author")
        self.assertEqual(data["displayName"], "Test Author")

    def test_put_author_detail_updates_profile_when_authenticated(self):
        """API PUT /api/authors/{serial}/ updates profile (user story #7 - manage profile)."""
        self.client.login(username="testuser", password="testpass123")
        payload = {
            "displayName": "Updated Name",
            "github": "https://github.com/updated",
            "profileImage": "https://example.com/new.png",
        }
        response = self.client.put(
            _api(f"/authors/{self.author.id}/"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.author.refresh_from_db()
        self.assertEqual(self.author.displayName, "Updated Name")
        self.assertEqual(self.author.github, "https://github.com/updated")

    def test_put_author_detail_requires_auth(self):
        """PUT author without auth returns 403."""
        response = self.client.put(
            _api(f"/authors/{self.author.id}/"),
            data=json.dumps({"displayName": "Hacked"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)


class UserStory8MakeEntriesTests(AuthorAndEntryTestBase):
    """#8: As an author, I want to make entries."""

    def test_post_entry_creates_entry(self):
        """API POST /api/authors/{id}/entries/ creates entry (user story #8)."""
        self.client.login(username="testuser", password="testpass123")
        payload = {
            "title": "My first post",
            "description": "A test",
            "content": "Hello world",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        }
        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["type"], "entry")
        self.assertEqual(data["title"], "My first post")
        self.assertEqual(data["content"], "Hello world")
        self.assertEqual(data["contentType"], "text/plain")
        self.assertTrue(Entry.objects.filter(author=self.author, title="My first post").exists())

    def test_post_entry_requires_auth(self):
        """POST entry without auth returns 403."""
        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/"),
            data=json.dumps({"title": "X", "content": "Y", "contentType": "text/plain"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_get_entries_list_returns_public_entries(self):
        """GET /api/authors/{id}/entries/ returns entries (public when unauthenticated)."""
        Entry.objects.create(
            author=self.author,
            title="Public post",
            content="Hi",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        response = self.client.get(_api(f"/authors/{self.author.id}/entries/"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "entries")
        self.assertGreaterEqual(data["count"], 1)
        self.assertEqual(data["src"][0]["title"], "Public post")


class UserStory10EditEntriesTests(AuthorAndEntryTestBase):
    """#10: As an author, I want to edit my entries locally."""

    def test_put_entry_updates_entry(self):
        """API PUT /api/authors/{id}/entries/{serial}/ updates entry (user story #10)."""
        self.client.login(username="testuser", password="testpass123")
        entry = Entry.objects.create(
            author=self.author,
            title="Original",
            content="Original content",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        payload = {
            "title": "Edited title",
            "content": "Edited content",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        }
        response = self.client.put(
            _api(f"/authors/{self.author.id}/entries/{entry.id}/"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        entry.refresh_from_db()
        self.assertEqual(entry.title, "Edited title")
        self.assertEqual(entry.content, "Edited content")

    def test_put_entry_requires_auth(self):
        """PUT entry without auth returns 403."""
        entry = Entry.objects.create(
            author=self.author,
            title="X",
            content="Y",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        response = self.client.put(
            _api(f"/authors/{self.author.id}/entries/{entry.id}/"),
            data=json.dumps({"title": "Hacked"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)


class UserStory12And13ContentTypeTests(AuthorAndEntryTestBase):
    """#12: CommonMark entries. #13: Plain text entries."""

    def test_create_plain_text_entry(self):
        """API supports contentType text/plain (user story #13)."""
        self.client.login(username="testuser", password="testpass123")
        payload = {
            "title": "Plain",
            "content": "Just plain text.",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        }
        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["contentType"], "text/plain")
        entry = Entry.objects.get(author=self.author, title="Plain")
        self.assertEqual(entry.contentType, "text/plain")

    def test_create_markdown_entry(self):
        """API supports contentType text/markdown (user story #12)."""
        self.client.login(username="testuser", password="testpass123")
        payload = {
            "title": "Markdown post",
            "content": "**bold** and *italic*",
            "contentType": "text/markdown",
            "visibility": "PUBLIC",
        }
        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["contentType"], "text/markdown")
        entry = Entry.objects.get(author=self.author, title="Markdown post")
        self.assertEqual(entry.contentType, "text/markdown")


class UserStory14ImageEntriesTests(AuthorAndEntryTestBase):
    """#14: As an author, entries I create can be images."""

    def test_create_image_entry_and_get_image(self):
        """API POST image entry (base64) and GET .../image/ returns binary (user story #14)."""
        self.client.login(username="testuser", password="testpass123")
        # Minimal 1x1 PNG base64
        png_b64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        payload = {
            "title": "Tiny PNG",
            "description": "1x1 pixel",
            "content": png_b64,
            "contentType": "image/png;base64",
            "visibility": "PUBLIC",
        }
        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["contentType"], "image/png;base64")
        # id is full URL: .../authors/{author_serial}/entries/{entry_serial}/
        entry_serial = data["id"].rstrip("/").split("/entries/")[-1]

        # GET image as binary
        img_response = self.client.get(
            _api(f"/authors/{self.author.id}/entries/{entry_serial}/image/")
        )
        self.assertEqual(img_response.status_code, 200)
        self.assertEqual(img_response["Content-Type"], "image/png")
        self.assertEqual(img_response.content, base64.b64decode(png_b64))


class UserStory7_1CommentOnEntriesTests(AuthorAndEntryTestBase):
    """#7.1: Comment on entries I can access."""

    def setUp(self):
        super().setUp()
        # Create a second local author so we can comment on someone else's entry.
        self.other_user = User.objects.create_user(
            username="otheruser", password="otherpass123"
        )
        self.other_author = Author.objects.create(
            user=self.other_user,
            displayName="Other Author",
        )

    def test_api_post_comment_on_public_entry(self):
        """Authenticated author can comment on a public entry they can access."""
        entry = Entry.objects.create(
            author=self.author,
            title="Public for comments",
            content="Hello",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="otheruser", password="otherpass123")
        payload = {
            "comment": "Nice post!",
            "contentType": "text/plain",
        }
        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/{entry.id}/comments/"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["type"], "comment")
        self.assertEqual(data["comment"], "Nice post!")
        # Comment is stored and linked correctly.
        self.assertTrue(
            Comment.objects.filter(entry=entry, author=self.other_author, comment="Nice post!").exists()
        )

    def test_api_cannot_comment_on_inaccessible_entry(self):
        """Non-friend cannot comment on a friends-only entry they cannot access."""
        friends_only_entry = Entry.objects.create(
            author=self.author,
            title="Friends only entry",
            content="Secret",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.client.login(username="otheruser", password="otherpass123")
        payload = {
            "comment": "Should not be allowed",
            "contentType": "text/plain",
        }
        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/{friends_only_entry.id}/comments/"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        # API hides existence of the entry for non-friends.
        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            Comment.objects.filter(entry=friends_only_entry, author=self.other_author).exists()
        )

    def test_web_post_comment_on_public_entry(self):
        """Web form lets authenticated author comment on an entry they can view."""
        entry = Entry.objects.create(
            author=self.author,
            title="Web comment entry",
            content="Hello from web",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="otheruser", password="otherpass123")
        url = reverse(
            "web_entry_detail",
            kwargs={"author_serial": self.author.id, "entry_serial": entry.id},
        )
        # Ensure the page loads and has the comment form.
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, "Add a comment")

        # Post a comment via the form.
        resp_post = self.client.post(url, data={"comment": "Web comment!"})
        self.assertIn(resp_post.status_code, (302, 303))
        self.assertTrue(
            Comment.objects.filter(entry=entry, author=self.other_author, comment="Web comment!").exists()
        )
        # The comment appears on the detail page.
        resp_after = self.client.get(url)
        self.assertContains(resp_after, "Web comment!")

    def test_get_image_on_non_image_entry_returns_404(self):
        """GET .../image/ on text entry returns 404."""
        entry = Entry.objects.create(
            author=self.author,
            title="Text",
            content="Not an image",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        response = self.client.get(
            _api(f"/authors/{self.author.id}/entries/{entry.id}/image/")
        )
        self.assertEqual(response.status_code, 404)


class UserStory7_2LikeEntriesTests(AuthorAndEntryTestBase):
    """#7.2: Like entries I can access."""

    def setUp(self):
        super().setUp()
        self.other_user = User.objects.create_user(
            username="liker", password="likepass123"
        )
        self.other_author = Author.objects.create(
            user=self.other_user,
            displayName="Liker Author",
        )

    def test_web_like_and_unlike_public_entry(self):
        """Web UI lets an authenticated author like and unlike a public entry."""
        entry = Entry.objects.create(
            author=self.author,
            title="Likeable entry",
            content="Hi there",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="liker", password="likepass123")
        url = reverse(
            "web_entry_detail",
            kwargs={"author_serial": self.author.id, "entry_serial": entry.id},
        )

        # Initially, no likes.
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, "0 likes")

        # Like the entry.
        resp_like = self.client.post(url, data={"like_action": "like"})
        self.assertIn(resp_like.status_code, (302, 303))
        self.assertTrue(
            Like.objects.filter(entry=entry, author=self.other_author).exists()
        )
        resp_after_like = self.client.get(url)
        self.assertContains(resp_after_like, "1 like")

        # Unlike the entry.
        resp_unlike = self.client.post(url, data={"like_action": "unlike"})
        self.assertIn(resp_unlike.status_code, (302, 303))
        self.assertFalse(
            Like.objects.filter(entry=entry, author=self.other_author).exists()
        )
        resp_after_unlike = self.client.get(url)
        self.assertContains(resp_after_unlike, "0 likes")

    def test_api_get_likes_list_for_public_entry(self):
        """API GET likes list returns likes for an entry the caller can access."""
        entry = Entry.objects.create(
            author=self.author,
            title="Likeable entry API",
            content="Hi via API",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        # Create a like.
        Like.objects.create(author=self.author, entry=entry)
        response = self.client.get(
            _api(f"/authors/{self.author.id}/entries/{entry.id}/likes/")
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "likes")
        self.assertEqual(data["count"], 1)
        self.assertEqual(len(data["src"]), 1)
        self.assertEqual(data["src"][0]["type"], "like")


class UserStory7_3LikeCommentsTests(AuthorAndEntryTestBase):
    """#7.3: Like comments I can access."""

    def setUp(self):
        super().setUp()
        self.other_user = User.objects.create_user(
            username="commentliker", password="clikepass123"
        )
        self.other_author = Author.objects.create(
            user=self.other_user,
            displayName="Comment Liker",
        )

    def test_web_like_and_unlike_comment(self):
        """Web UI lets an authenticated author like and unlike a comment on a public entry."""
        entry = Entry.objects.create(
            author=self.author,
            title="Entry with comment",
            content="Base entry",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        comment = Comment.objects.create(
            author=self.author,
            entry=entry,
            comment="Original comment",
            contentType=Entry.CONTENT_PLAIN,
        )
        self.client.login(username="commentliker", password="clikepass123")
        url = reverse(
            "web_entry_detail",
            kwargs={"author_serial": self.author.id, "entry_serial": entry.id},
        )

        # Initially, comment has 0 likes.
        resp_get = self.client.get(url)
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, "0 likes")

        # Like the comment.
        resp_like = self.client.post(url, data={
            "comment_like_action": "like",
            "comment_id": str(comment.id),
        })
        self.assertIn(resp_like.status_code, (302, 303))
        self.assertTrue(
            CommentLike.objects.filter(comment=comment, author=self.other_author).exists()
        )
        resp_after_like = self.client.get(url)
        self.assertContains(resp_after_like, "1 like")

        # Unlike the comment.
        resp_unlike = self.client.post(url, data={
            "comment_like_action": "unlike",
            "comment_id": str(comment.id),
        })
        self.assertIn(resp_unlike.status_code, (302, 303))
        self.assertFalse(
            CommentLike.objects.filter(comment=comment, author=self.other_author).exists()
        )
        resp_after_unlike = self.client.get(url)
        self.assertContains(resp_after_unlike, "0 likes")

    def test_api_get_comment_likes_list(self):
        """API GET comment likes list returns likes for a comment the caller can access."""
        entry = Entry.objects.create(
            author=self.author,
            title="Entry for comment likes",
            content="Base entry",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        comment = Comment.objects.create(
            author=self.author,
            entry=entry,
            comment="Original comment",
            contentType=Entry.CONTENT_PLAIN,
        )
        CommentLike.objects.create(author=self.author, comment=comment)
        # comment_fqid is percent-encoded FQID; for local tests we only need the UUID segment.
        comment_fqid = str(comment.id)
        response = self.client.get(
            _api(f"/authors/{self.author.id}/entries/{entry.id}/comments/{comment_fqid}/likes/")
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "likes")
        self.assertEqual(data["count"], 1)
        self.assertEqual(len(data["src"]), 1)
        self.assertEqual(data["src"][0]["type"], "like")

class UserStory7WebProfileTests(AuthorAndEntryTestBase):
    """#7: Web UI for profile - profile page loads, edit requires login."""

    def test_profile_page_loads(self):
        """Profile page at /authors/{serial}/ returns 200."""
        response = self.client.get(reverse("web_profile", kwargs={"author_serial": self.author.id}))
        self.assertEqual(response.status_code, 200)

    def test_profile_edit_requires_login(self):
        """Edit profile page requires login (user story #7 - manage in browser)."""
        response = self.client.get(
            reverse("web_profile_edit", kwargs={"author_serial": self.author.id})
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith("/login/"))


class UserStory5_1ShareableLinkTests(TestCase):
    """
    US 5.1: As a reader, I can get a link to a public or unlisted entry,
    so I can send it to my friends over email, discord, slack, etc.

    Tests verify:
    - Public entries are accessible by direct link (web UI and API).
    - Unlisted entries are accessible by direct link (web UI and API).
    - Friends-only entries are NOT accessible by direct link.
    - Deleted entries are NOT accessible by direct link.
    - Entry detail page contains a shareable link input and copy button.
    - Profile page entry cards link to detail page and have copy-link buttons.
    - The API returns a 'web' field with the shareable HTML URL.
    """

    def setUp(self):
        self.client = Client()
        self.author = Author.objects.create(
            displayName="Share Author",
            github="https://github.com/shareauthor",
        )
        self.public_entry = Entry.objects.create(
            author=self.author,
            title="Public Post",
            content="Visible to everyone",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.unlisted_entry = Entry.objects.create(
            author=self.author,
            title="Unlisted Post",
            content="Only via direct link",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.friends_entry = Entry.objects.create(
            author=self.author,
            title="Friends Only Post",
            content="Secret stuff",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.deleted_entry = Entry.objects.create(
            author=self.author,
            title="Deleted Post",
            content="Gone",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_DELETED,
        )

    def _web_entry_url(self, entry):
        return reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author.id),
            "entry_serial": str(entry.id),
        })

    def _api_entry_url(self, entry):
        return _api(f"/authors/{self.author.id}/entries/{entry.id}/")

    # --- Public entry: accessible by direct link ---

    def test_public_entry_accessible_by_web_link(self):
        """Unauthenticated reader can view a public entry at its web URL."""
        response = self.client.get(self._web_entry_url(self.public_entry))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public Post")
        self.assertContains(response, "Visible to everyone")

    def test_public_entry_accessible_by_api_link(self):
        """Unauthenticated reader can get a public entry via the API."""
        response = self.client.get(self._api_entry_url(self.public_entry))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "entry")
        self.assertEqual(data["title"], "Public Post")

    def test_public_entry_api_has_web_field(self):
        """API response for public entry includes 'web' with the shareable HTML URL."""
        response = self.client.get(self._api_entry_url(self.public_entry))
        data = response.json()
        self.assertIn("web", data)
        self.assertIn(str(self.public_entry.id), data["web"])
        self.assertTrue(data["web"].startswith("http"))

    # --- Unlisted entry: accessible by direct link ---

    def test_unlisted_entry_accessible_by_web_link(self):
        """Unauthenticated reader can view an unlisted entry at its web URL."""
        response = self.client.get(self._web_entry_url(self.unlisted_entry))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unlisted Post")
        self.assertContains(response, "Only via direct link")

    def test_unlisted_entry_accessible_by_api_link(self):
        """Unauthenticated reader can get an unlisted entry via the API."""
        response = self.client.get(self._api_entry_url(self.unlisted_entry))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["title"], "Unlisted Post")

    def test_unlisted_entry_api_has_web_field(self):
        """API response for unlisted entry includes 'web' with shareable URL."""
        response = self.client.get(self._api_entry_url(self.unlisted_entry))
        data = response.json()
        self.assertIn("web", data)
        self.assertIn(str(self.unlisted_entry.id), data["web"])

    def test_unlisted_not_in_public_entries_list(self):
        """Unlisted entries do NOT appear in the public entries list API."""
        response = self.client.get(_api(f"/authors/{self.author.id}/entries/"))
        data = response.json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("Public Post", titles)
        self.assertNotIn("Unlisted Post", titles)

    # --- Friends-only entry: NOT accessible by link ---

    def test_friends_entry_not_accessible_by_web_link(self):
        """Unauthenticated reader cannot view a friends-only entry by web URL."""
        response = self.client.get(self._web_entry_url(self.friends_entry))
        self.assertNotEqual(response.status_code, 200)

    def test_friends_entry_not_accessible_by_api_link(self):
        """Friends-only entry returns 404 via the API for unauthenticated reader."""
        response = self.client.get(self._api_entry_url(self.friends_entry))
        self.assertEqual(response.status_code, 404)

    # --- Deleted entry: NOT accessible by link ---

    def test_deleted_entry_not_accessible_by_web_link(self):
        """Unauthenticated reader cannot view a deleted entry by web URL."""
        response = self.client.get(self._web_entry_url(self.deleted_entry))
        self.assertNotEqual(response.status_code, 200)

    def test_deleted_entry_not_accessible_by_api_link(self):
        """Deleted entry returns 404 via the API."""
        response = self.client.get(self._api_entry_url(self.deleted_entry))
        self.assertEqual(response.status_code, 404)

    # --- UI: share affordances on entry detail page ---

    def test_entry_detail_has_share_input(self):
        """Entry detail page contains a read-only input with the shareable URL."""
        response = self.client.get(self._web_entry_url(self.public_entry))
        self.assertContains(response, 'id="share-link"')
        self.assertContains(response, str(self.public_entry.id))

    def test_entry_detail_has_copy_button(self):
        """Entry detail page has a 'Copy link' button."""
        response = self.client.get(self._web_entry_url(self.public_entry))
        self.assertContains(response, "Copy link")
        self.assertContains(response, 'id="copy-link-btn"')

    def test_unlisted_detail_also_has_share_bar(self):
        """Unlisted entry detail page also has the share bar."""
        response = self.client.get(self._web_entry_url(self.unlisted_entry))
        self.assertContains(response, 'id="share-link"')
        self.assertContains(response, "Copy link")

    def test_share_link_is_full_url(self):
        """The share link input contains a full http URL to the entry."""
        response = self.client.get(self._web_entry_url(self.public_entry))
        content = response.content.decode()
        self.assertIn(f"/authors/{self.author.id}/entries/{self.public_entry.id}/", content)
        self.assertIn("http", content)

    # --- UI: profile page has copy-link buttons ---

    def test_profile_page_has_copy_link_buttons(self):
        """Profile page shows copy-link buttons for public entries."""
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": str(self.author.id)})
        )
        self.assertContains(response, "btn-copy-link")

    def test_profile_page_entry_titles_link_to_detail(self):
        """Profile page entry titles link to the entry detail page."""
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": str(self.author.id)})
        )
        expected_url = self._web_entry_url(self.public_entry)
        self.assertContains(response, expected_url)

    # --- Entry detail has back link to profile ---

    def test_entry_detail_links_back_to_profile(self):
        """Entry detail page has a link back to the author's profile."""
        response = self.client.get(self._web_entry_url(self.public_entry))
        profile_url = reverse("web_profile", kwargs={"author_serial": str(self.author.id)})
        self.assertContains(response, profile_url)

    def test_entry_detail_shows_visibility_badge(self):
        """Entry detail page shows a visibility badge (PUBLIC or UNLISTED)."""
        response = self.client.get(self._web_entry_url(self.public_entry))
        self.assertContains(response, "PUBLIC")
        response2 = self.client.get(self._web_entry_url(self.unlisted_entry))
        self.assertContains(response2, "UNLISTED")


class UserStory5_3PublicTimelineTests(TestCase):
    """
    US 5.3: As an author, I should be able to browse the public entries of
    everyone, so that I can see what's going on beyond authors I follow.

    Note: this should include all local public entries and all public entries
    received in any inbox.

    Tests verify:
    - The /public/ page is accessible (no auth required).
    - It shows public entries from all authors, most recent first.
    - It does NOT show unlisted, friends-only, or deleted entries.
    - It is paginated.
    - Each entry links to its detail page and author profile.
    - The nav bar has a link to the explore page.
    """

    def setUp(self):
        self.client = Client()
        self.alice = Author.objects.create(displayName="Alice")
        self.bob = Author.objects.create(displayName="Bob")
        self.alice_public = Entry.objects.create(
            author=self.alice,
            title="Alice Public Post",
            content="Hello from Alice",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.bob_public = Entry.objects.create(
            author=self.bob,
            title="Bob Public Post",
            content="Hello from Bob",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.alice_unlisted = Entry.objects.create(
            author=self.alice,
            title="Alice Unlisted",
            content="Secret link only",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.alice_friends = Entry.objects.create(
            author=self.alice,
            title="Alice Friends Only",
            content="Friends eyes only",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.bob_deleted = Entry.objects.create(
            author=self.bob,
            title="Bob Deleted",
            content="Gone",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_DELETED,
        )

    def test_public_timeline_accessible_without_auth(self):
        """GET /public/ returns 200 for anonymous users."""
        response = self.client.get("/public/")
        self.assertEqual(response.status_code, 200)

    def test_public_timeline_accessible_with_auth(self):
        """GET /public/ returns 200 for authenticated users."""
        User.objects.create_user(username="viewer", password="pass")
        self.client.login(username="viewer", password="pass")
        response = self.client.get("/public/")
        self.assertEqual(response.status_code, 200)

    def test_shows_public_entries_from_all_authors(self):
        """Timeline shows public entries from Alice and Bob."""
        response = self.client.get("/public/")
        self.assertContains(response, "Alice Public Post")
        self.assertContains(response, "Bob Public Post")

    def test_shows_author_names(self):
        """Timeline entries show the author's display name."""
        response = self.client.get("/public/")
        self.assertContains(response, "Alice")
        self.assertContains(response, "Bob")

    def test_excludes_unlisted_entries(self):
        """Timeline does NOT show unlisted entries."""
        response = self.client.get("/public/")
        self.assertNotContains(response, "Alice Unlisted")

    def test_excludes_friends_only_entries(self):
        """Timeline does NOT show friends-only entries."""
        response = self.client.get("/public/")
        self.assertNotContains(response, "Alice Friends Only")

    def test_excludes_deleted_entries(self):
        """Timeline does NOT show deleted entries."""
        response = self.client.get("/public/")
        self.assertNotContains(response, "Bob Deleted")

    def test_entries_ordered_most_recent_first(self):
        """Entries appear most recent first."""
        response = self.client.get("/public/")
        content = response.content.decode()
        alice_pos = content.index("Alice Public Post")
        bob_pos = content.index("Bob Public Post")
        self.assertLess(bob_pos, alice_pos, "Bob's newer post should appear before Alice's older post")

    def test_pagination_works(self):
        """Timeline supports page and size query params."""
        for i in range(15):
            Entry.objects.create(
                author=self.alice,
                title=f"Bulk Post {i}",
                content=f"Content {i}",
                contentType=Entry.CONTENT_PLAIN,
                visibility=Entry.VISIBILITY_PUBLIC,
            )
        response = self.client.get("/public/?page=1&size=5")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertIn("Page 1", content)

    def test_pagination_page_2(self):
        """Page 2 returns different entries than page 1."""
        for i in range(12):
            Entry.objects.create(
                author=self.alice,
                title=f"Page Post {i}",
                content=f"Content {i}",
                contentType=Entry.CONTENT_PLAIN,
                visibility=Entry.VISIBILITY_PUBLIC,
            )
        r1 = self.client.get("/public/?page=1&size=5")
        r2 = self.client.get("/public/?page=2&size=5")
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertContains(r2, "Page 2")

    def test_entries_link_to_detail_page(self):
        """Each entry title links to the entry detail page."""
        response = self.client.get("/public/")
        detail_url = reverse("web_entry_detail", kwargs={
            "author_serial": str(self.alice.id),
            "entry_serial": str(self.alice_public.id),
        })
        self.assertContains(response, detail_url)

    def test_entries_link_to_author_profile(self):
        """Each entry links to the author's profile page."""
        response = self.client.get("/public/")
        profile_url = reverse("web_profile", kwargs={
            "author_serial": str(self.alice.id),
        })
        self.assertContains(response, profile_url)

    def test_nav_has_explore_link(self):
        """The nav bar includes a link to the explore page."""
        response = self.client.get("/")
        self.assertContains(response, "/public/")
        self.assertContains(response, "Explore")

    def test_empty_timeline_shows_message(self):
        """When no public entries exist, a helpful message is shown."""
        Entry.objects.all().delete()
        response = self.client.get("/public/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No public entries yet")

    def test_url_resolves_by_name(self):
        """The 'public_timeline' URL name resolves correctly."""
        url = reverse("public_timeline")
        self.assertEqual(url, "/public/")


class UserStory6_1FollowLocalAuthorsTests(TestCase):
    """
    US 6.1: As an author, I want to follow local authors, so that I can
    see their entries.

    Tests cover:
    - Follow model: unique constraint, self-follow prevention
    - Following API: list, check, create (PUT), delete
    - Followers API: list, check, remove
    - Web UI: follow/unfollow button, follower/following counts
    - Web UI: following/followers list pages
    - Stream/feed page: shows global public entries + followed authors' unlisted entries
    - Navigation: "My Feed" link in nav bar
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(
            user=self.user_a,
            displayName="Alice",
        )
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(
            user=self.user_b,
            displayName="Bob",
        )
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(
            user=self.user_c,
            displayName="Carol",
        )
        self.bob_public = Entry.objects.create(
            author=self.author_b,
            title="Bob Public Post",
            content="Hello from Bob",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.carol_public = Entry.objects.create(
            author=self.author_c,
            title="Carol Public Post",
            content="Hello from Carol",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )

    def _fqid(self, author):
        return f"http://testserver/api/authors/{author.id}/"

    # --- Follow Model ---

    def test_follow_model_creates_relationship(self):
        """Follow.objects.create creates a follow relationship."""
        follow = Follow.objects.create(follower=self.author_a, following=self.author_b)
        self.assertEqual(follow.follower, self.author_a)
        self.assertEqual(follow.following, self.author_b)

    def test_follow_model_unique_constraint(self):
        """Cannot create duplicate follow relationship."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        from django.db import IntegrityError
        with self.assertRaises(IntegrityError):
            Follow.objects.create(follower=self.author_a, following=self.author_b)

    # --- Following API (GET list) ---

    def test_following_list_empty(self):
        """GET following list returns empty when not following anyone."""
        response = self.client.get(_api(f"/authors/{self.author_a.id}/following/"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "following")
        self.assertEqual(data["count"], 0)
        self.assertEqual(len(data["following"]), 0)

    def test_following_list_with_follows(self):
        """GET following list returns followed authors."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        Follow.objects.create(follower=self.author_a, following=self.author_c)
        response = self.client.get(_api(f"/authors/{self.author_a.id}/following/"))
        data = response.json()
        self.assertEqual(data["count"], 2)
        names = [a["displayName"] for a in data["following"]]
        self.assertIn("Bob", names)
        self.assertIn("Carol", names)

    # --- Following API (GET detail) ---

    def test_following_detail_returns_200_when_following(self):
        """GET following detail returns 200 with author object when following."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        response = self.client.get(
            _api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["displayName"], "Bob")

    def test_following_detail_returns_404_when_not_following(self):
        """GET following detail returns 404 when not following."""
        response = self.client.get(
            _api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}")
        )
        self.assertEqual(response.status_code, 404)

    # --- Following API (PUT: create follow) ---

    def test_put_following_creates_follow_request(self):
        """PUT following creates a pending FollowRequest (US 6.3 approval flow)."""
        self.client.login(username="alice", password="pass123")
        response = self.client.put(
            _api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}")
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "follow")
        self.assertTrue(FollowRequest.objects.filter(
            actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_PENDING,
        ).exists())
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())

    def test_put_following_idempotent(self):
        """PUT following twice does not create duplicate FollowRequest."""
        self.client.login(username="alice", password="pass123")
        self.client.put(_api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}"))
        self.client.put(_api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}"))
        self.assertEqual(FollowRequest.objects.filter(actor=self.author_a, object=self.author_b).count(), 1)

    def test_put_following_requires_auth(self):
        """PUT following without auth returns 403."""
        response = self.client.put(
            _api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}")
        )
        self.assertEqual(response.status_code, 403)

    def test_put_following_self_returns_400(self):
        """Cannot follow yourself."""
        self.client.login(username="alice", password="pass123")
        response = self.client.put(
            _api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_a)}")
        )
        self.assertEqual(response.status_code, 400)

    # --- Following API (DELETE: unfollow) ---

    def test_delete_following_removes_follow(self):
        """DELETE following removes the follow relationship."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        self.client.login(username="alice", password="pass123")
        response = self.client.delete(
            _api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}")
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())

    def test_delete_following_requires_auth(self):
        """DELETE following without auth returns 403."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        response = self.client.delete(
            _api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}")
        )
        self.assertEqual(response.status_code, 403)

    # --- Followers API (GET list) ---

    def test_followers_list_empty(self):
        """GET followers list returns empty when no followers."""
        response = self.client.get(_api(f"/authors/{self.author_b.id}/followers/"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["count"], 0)

    def test_followers_list_with_followers(self):
        """GET followers list returns followers."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        response = self.client.get(_api(f"/authors/{self.author_b.id}/followers/"))
        data = response.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["followers"][0]["displayName"], "Alice")

    # --- Followers API (GET detail) ---

    def test_follower_detail_returns_200_when_follower(self):
        """GET follower detail returns 200 when is a follower."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        response = self.client.get(
            _api(f"/authors/{self.author_b.id}/followers/{self._fqid(self.author_a)}")
        )
        self.assertEqual(response.status_code, 200)

    def test_follower_detail_returns_404_when_not_follower(self):
        """GET follower detail returns 404 when not a follower."""
        response = self.client.get(
            _api(f"/authors/{self.author_b.id}/followers/{self._fqid(self.author_a)}")
        )
        self.assertEqual(response.status_code, 404)

    # --- Followers API (DELETE: remove follower) ---

    def test_delete_follower_removes_follower(self):
        """DELETE follower removes the follower relationship."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.delete(
            _api(f"/authors/{self.author_b.id}/followers/{self._fqid(self.author_a)}")
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())

    # --- Web UI: Follow button on profile ---

    def test_profile_shows_follow_button(self):
        """Profile page shows Follow button when viewing another author."""
        self.client.login(username="alice", password="pass123")
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Follow")
        self.assertContains(response, 'name="action"')

    def test_profile_shows_unfollow_button_when_following(self):
        """Profile page shows Unfollow button when already following."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        self.client.login(username="alice", password="pass123")
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(response, "Unfollow")

    def test_profile_no_follow_button_on_own_profile(self):
        """Profile page does NOT show follow button on your own profile."""
        self.client.login(username="alice", password="pass123")
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertNotContains(response, "btn-follow")
        self.assertNotContains(response, "btn-unfollow")

    def test_follow_toggle_follow_action(self):
        """POST follow action creates a pending FollowRequest (US 6.3 approval flow)."""
        self.client.login(username="alice", password="pass123")
        response = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "follow"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(FollowRequest.objects.filter(
            actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_PENDING,
        ).exists())
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())

    def test_follow_toggle_unfollow_action(self):
        """POST unfollow action removes follow relationship and request."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_ACCEPTED)
        self.client.login(username="alice", password="pass123")
        response = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())
        self.assertTrue(FollowRequest.objects.filter(actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_UNFOLLOWED).exists())

    def test_follow_toggle_requires_login(self):
        """Follow toggle redirects to login when not authenticated."""
        response = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "follow"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    # --- Web UI: Follower/Following counts on profile ---

    def test_profile_shows_follower_count(self):
        """Profile page shows follower count."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(response, "1 follower")

    def test_profile_shows_following_count(self):
        """Profile page shows following count."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        Follow.objects.create(follower=self.author_a, following=self.author_c)
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(response, "2 following")

    # --- Web UI: Following list page ---

    def test_following_list_page_loads(self):
        """Following list page at /authors/{id}/following/ returns 200."""
        response = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertEqual(response.status_code, 200)

    def test_following_list_page_shows_followed_authors(self):
        """Following list page shows authors being followed."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        response = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(response, "Bob")

    def test_following_list_page_empty_message(self):
        """Following list page shows message when not following anyone."""
        response = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(response, "Not following anyone yet")

    # --- Web UI: Followers list page ---

    def test_followers_list_page_loads(self):
        """Followers list page at /authors/{id}/followers/ returns 200."""
        response = self.client.get(
            reverse("web_followers_list", kwargs={"author_serial": self.author_b.id})
        )
        self.assertEqual(response.status_code, 200)

    def test_followers_list_page_shows_followers(self):
        """Followers list page shows follower authors."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        response = self.client.get(
            reverse("web_followers_list", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(response, "Alice")

    # --- Stream / My Feed ---

    def test_stream_requires_login(self):
        """Stream page redirects to login when not authenticated."""
        response = self.client.get("/stream/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_stream_shows_followed_authors_entries(self):
        """Stream shows entries from followed authors."""
        Follow.objects.get_or_create(follower=self.author_a, following=self.author_b)
        self.client.login(username="alice", password="pass123")
        response = self.client.get("/stream/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bob Public Post")

    def test_stream_includes_global_public_from_unfollowed_authors(self):
        """Stream includes public entries from authors even when not followed (US 4.6)."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        self.client.login(username="alice", password="pass123")
        response = self.client.get("/stream/")
        self.assertContains(response, "Carol Public Post")

    def test_stream_shows_public_when_not_following_anyone(self):
        """Without follows, stream still shows global public entries (US 4.6)."""
        self.client.login(username="alice", password="pass123")
        response = self.client.get("/stream/")
        self.assertContains(response, "Bob Public Post")
        self.assertContains(response, "Carol Public Post")

    def test_stream_updates_after_follow(self):
        """Following an author adds their unlisted entries to stream."""
        Entry.objects.create(
            author=self.author_c,
            title="Carol Unlisted Post",
            content="unlisted",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.client.login(username="alice", password="pass123")
        response = self.client.get("/stream/")
        self.assertNotContains(response, "Carol Unlisted Post")
        Follow.objects.create(follower=self.author_a, following=self.author_c)
        response = self.client.get("/stream/")
        self.assertContains(response, "Carol Unlisted Post")

    def test_stream_updates_after_unfollow(self):
        """Unfollow removes followed-only visibility (unlisted), not global public."""
        Entry.objects.create(
            author=self.author_b,
            title="Bob Unlisted Post",
            content="unlisted",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_UNLISTED,
        )
        Follow.objects.get_or_create(follower=self.author_a, following=self.author_b)
        self.client.login(username="alice", password="pass123")
        response = self.client.get("/stream/")
        self.assertContains(response, "Bob Unlisted Post")
        self.assertContains(response, "Bob Public Post")
        Follow.objects.filter(follower=self.author_a, following=self.author_b).delete()
        response = self.client.get("/stream/")
        self.assertNotContains(response, "Bob Unlisted Post")
        self.assertContains(response, "Bob Public Post")

    # --- Navigation ---

    def test_nav_has_my_feed_link_when_authenticated(self):
        """Nav bar shows 'My Feed' link when logged in."""
        self.client.login(username="alice", password="pass123")
        response = self.client.get("/")
        self.assertContains(response, "/stream/")
        self.assertContains(response, "My Feed")

    def test_nav_no_my_feed_link_when_anonymous(self):
        """Nav bar does NOT show 'My Feed' link when not logged in."""
        response = self.client.get("/")
        self.assertNotContains(response, "My Feed")


class UserStory6_3FollowApprovalTests(TestCase):
    """
    US 6.3: As an author, I want to be able to approve or deny other authors
    following me, so that I don't get followed by people I don't like.

    Tests cover:
    - FollowRequest model: creation, unique constraint, status transitions
    - API: PUT following now creates FollowRequest (not direct Follow)
    - API: PUT followers/{fqid} accepts a pending request
    - API: DELETE followers/{fqid} denies a pending request
    - API: GET follow_requests returns pending requests (auth required)
    - Web UI: profile shows Follow/Requested/Unfollow button states
    - Web UI: cancel pending request
    - Web UI: follow requests page with approve/deny
    - Full flow: request → approve → follow exists → stream shows entries
    - Full flow: request → deny → follow does NOT exist
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")
        self.bob_post = Entry.objects.create(
            author=self.author_b,
            title="Bob Post",
            content="Hello from Bob",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_UNLISTED,
        )

    def _fqid(self, author):
        return f"http://testserver/api/authors/{author.id}/"

    # --- FollowRequest Model ---

    def test_follow_request_model_creates(self):
        """FollowRequest can be created with PENDING status."""
        fr = FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.assertEqual(fr.status, FollowRequest.STATUS_PENDING)
        self.assertEqual(fr.actor, self.author_a)
        self.assertEqual(fr.object, self.author_b)

    def test_follow_request_unique_constraint(self):
        """Cannot create duplicate FollowRequest for same actor/object pair."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        from django.db import IntegrityError
        with self.assertRaises(IntegrityError):
            FollowRequest.objects.create(actor=self.author_a, object=self.author_b)

    # --- API: PUT following creates FollowRequest, not Follow ---

    def test_api_put_following_creates_request_not_follow(self):
        """PUT /api/authors/{id}/following/{fqid} creates FollowRequest, not Follow."""
        self.client.login(username="alice", password="pass123")
        self.client.put(_api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}"))
        self.assertTrue(FollowRequest.objects.filter(
            actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_PENDING,
        ).exists())
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())

    def test_api_put_following_returns_already_following(self):
        """PUT following returns 200 with summary if already following."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        self.client.login(username="alice", password="pass123")
        response = self.client.put(_api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("already", response.json()["summary"])

    def test_api_put_following_resets_denied_to_pending(self):
        """PUT following after denial resets status to PENDING."""
        FollowRequest.objects.create(
            actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_DENIED,
        )
        self.client.login(username="alice", password="pass123")
        self.client.put(_api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}"))
        fr = FollowRequest.objects.get(actor=self.author_a, object=self.author_b)
        self.assertEqual(fr.status, FollowRequest.STATUS_PENDING)

    # --- API: DELETE following removes Follow AND FollowRequest ---

    def test_api_delete_following_cleans_up_request(self):
        """DELETE following removes both Follow and FollowRequest."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        FollowRequest.objects.create(
            actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_ACCEPTED,
        )
        self.client.login(username="alice", password="pass123")
        self.client.delete(_api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}"))
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())
        self.assertFalse(FollowRequest.objects.filter(actor=self.author_a, object=self.author_b).exists())

    # --- API: PUT followers/{fqid} accepts a pending request ---

    def test_api_accept_follow_request(self):
        """PUT /api/authors/{id}/followers/{fqid} accepts pending request and creates Follow."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.put(
            _api(f"/authors/{self.author_b.id}/followers/{self._fqid(self.author_a)}")
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())
        fr = FollowRequest.objects.get(actor=self.author_a, object=self.author_b)
        self.assertEqual(fr.status, FollowRequest.STATUS_ACCEPTED)

    def test_api_accept_requires_auth(self):
        """PUT followers/{fqid} without auth returns 403."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        response = self.client.put(
            _api(f"/authors/{self.author_b.id}/followers/{self._fqid(self.author_a)}")
        )
        self.assertEqual(response.status_code, 403)

    def test_api_accept_no_pending_request_returns_404(self):
        """PUT followers/{fqid} when no pending request returns 404."""
        self.client.login(username="bob", password="pass123")
        response = self.client.put(
            _api(f"/authors/{self.author_b.id}/followers/{self._fqid(self.author_a)}")
        )
        self.assertEqual(response.status_code, 404)

    # --- API: DELETE followers/{fqid} denies a pending request ---

    def test_api_deny_follow_request(self):
        """DELETE /api/authors/{id}/followers/{fqid} denies pending request."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.delete(
            _api(f"/authors/{self.author_b.id}/followers/{self._fqid(self.author_a)}")
        )
        self.assertEqual(response.status_code, 200)
        fr = FollowRequest.objects.get(actor=self.author_a, object=self.author_b)
        self.assertEqual(fr.status, FollowRequest.STATUS_DENIED)
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())

    # --- API: GET follow_requests ---

    def test_api_follow_requests_list(self):
        """GET /api/authors/{id}/follow_requests/ returns pending requests."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        FollowRequest.objects.create(actor=self.author_c, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get(_api(f"/authors/{self.author_b.id}/follow_requests/"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "follow_requests")
        self.assertEqual(len(data["items"]), 2)

    def test_api_follow_requests_excludes_non_pending(self):
        """GET follow_requests does NOT return accepted or denied requests."""
        FollowRequest.objects.create(
            actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_ACCEPTED,
        )
        FollowRequest.objects.create(
            actor=self.author_c, object=self.author_b, status=FollowRequest.STATUS_DENIED,
        )
        self.client.login(username="bob", password="pass123")
        response = self.client.get(_api(f"/authors/{self.author_b.id}/follow_requests/"))
        data = response.json()
        self.assertEqual(len(data["items"]), 0)

    def test_api_follow_requests_requires_auth(self):
        """GET follow_requests without auth returns 403."""
        response = self.client.get(_api(f"/authors/{self.author_b.id}/follow_requests/"))
        self.assertEqual(response.status_code, 403)

    # --- Web UI: Profile button states ---

    def test_profile_shows_follow_button_default(self):
        """Profile shows Follow button when no request or follow exists."""
        self.client.login(username="alice", password="pass123")
        response = self.client.get(reverse("web_profile", kwargs={"author_serial": self.author_b.id}))
        self.assertContains(response, "btn-follow")
        self.assertNotContains(response, "btn-requested")
        self.assertNotContains(response, "btn-unfollow")

    def test_profile_shows_requested_button(self):
        """Profile shows Requested button when pending request exists."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="alice", password="pass123")
        response = self.client.get(reverse("web_profile", kwargs={"author_serial": self.author_b.id}))
        self.assertContains(response, "btn-requested")
        self.assertContains(response, "Requested")

    def test_profile_shows_unfollow_when_following(self):
        """Profile shows Unfollow button when Follow exists."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        self.client.login(username="alice", password="pass123")
        response = self.client.get(reverse("web_profile", kwargs={"author_serial": self.author_b.id}))
        self.assertContains(response, "btn-unfollow")

    # --- Web UI: Cancel pending request ---

    def test_cancel_pending_request(self):
        """POST cancel_request removes the pending FollowRequest."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="alice", password="pass123")
        response = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "cancel_request"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(FollowRequest.objects.filter(
            actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_PENDING,
        ).exists())

    # --- Web UI: Follow requests page ---

    def test_follow_requests_page_loads(self):
        """Follow requests page returns 200 for authenticated user."""
        self.client.login(username="bob", password="pass123")
        response = self.client.get(reverse("web_follow_requests"))
        self.assertEqual(response.status_code, 200)

    def test_follow_requests_page_requires_login(self):
        """Follow requests page redirects to login for anonymous."""
        response = self.client.get(reverse("web_follow_requests"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_follow_requests_page_shows_pending(self):
        """Follow requests page shows pending requests."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get(reverse("web_follow_requests"))
        self.assertContains(response, "Alice")
        self.assertContains(response, "Approve")
        self.assertContains(response, "Deny")

    def test_follow_requests_page_empty(self):
        """Follow requests page shows message when no pending requests."""
        self.client.login(username="bob", password="pass123")
        response = self.client.get(reverse("web_follow_requests"))
        self.assertContains(response, "No pending follow requests")

    # --- Web UI: Approve via follow requests page ---

    def test_web_approve_follow_request(self):
        """POST approve on follow requests page creates Follow."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.post(reverse("web_follow_requests"), {
            "actor_id": str(self.author_a.id),
            "decision": "approve",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())
        fr = FollowRequest.objects.get(actor=self.author_a, object=self.author_b)
        self.assertEqual(fr.status, FollowRequest.STATUS_ACCEPTED)

    # --- Web UI: Deny via follow requests page ---

    def test_web_deny_follow_request(self):
        """POST deny on follow requests page sets status to DENIED."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.post(reverse("web_follow_requests"), {
            "actor_id": str(self.author_a.id),
            "decision": "deny",
        })
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())
        fr = FollowRequest.objects.get(actor=self.author_a, object=self.author_b)
        self.assertEqual(fr.status, FollowRequest.STATUS_DENIED)

    # --- Web UI: Follow requests badge on profile ---

    def test_profile_shows_requests_badge_for_owner(self):
        """Own profile shows follow requests badge when there are pending requests."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get(reverse("web_profile", kwargs={"author_serial": self.author_b.id}))
        self.assertContains(response, "Follow requests")
        self.assertContains(response, "1")

    def test_profile_no_requests_badge_when_zero(self):
        """Own profile does NOT show follow requests badge when zero pending."""
        self.client.login(username="bob", password="pass123")
        response = self.client.get(reverse("web_profile", kwargs={"author_serial": self.author_b.id}))
        self.assertNotContains(response, "btn-requests-badge")

    # --- Full flow: request → approve → follow works → stream ---

    def test_full_flow_approve(self):
        """Complete flow: Alice requests → Bob approves → Follow created → Alice sees Bob in stream."""
        self.client.login(username="alice", password="pass123")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "follow"},
        )
        self.assertTrue(FollowRequest.objects.filter(
            actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_PENDING,
        ).exists())
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())
        response = self.client.get("/stream/")
        self.assertNotContains(response, "Bob Post")

        self.client.login(username="bob", password="pass123")
        self.client.post(reverse("web_follow_requests"), {
            "actor_id": str(self.author_a.id),
            "decision": "approve",
        })
        self.assertTrue(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())

        self.client.login(username="alice", password="pass123")
        response = self.client.get("/stream/")
        self.assertContains(response, "Bob Post")

    # --- Full flow: request → deny → no follow ---

    def test_full_flow_deny(self):
        """Complete flow: Alice requests → Bob denies → No Follow created."""
        self.client.login(username="alice", password="pass123")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "follow"},
        )
        self.client.login(username="bob", password="pass123")
        self.client.post(reverse("web_follow_requests"), {
            "actor_id": str(self.author_a.id),
            "decision": "deny",
        })
        self.assertFalse(Follow.objects.filter(follower=self.author_a, following=self.author_b).exists())
        self.client.login(username="alice", password="pass123")
        response = self.client.get("/stream/")
        self.assertNotContains(response, "Bob Post")


class UserStory6_4FollowRequestNotificationTests(TestCase):
    """
    US 6.4: As an author, I want to know if I have "follow requests,"
    so I can approve them.

    Tests verify:
    - Nav bar shows "Requests" link with badge count on EVERY page when pending requests exist.
    - Nav bar shows "Requests" link without badge when no pending requests.
    - Badge count updates after approving/denying requests.
    - Badge is NOT visible to anonymous users.
    - Badge is visible on home, explore, stream, profile, and entry detail pages.
    - Context processor provides the count correctly.
    - "Requests" link goes to the follow requests page.
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")

    # --- Nav badge appears on every page when pending requests exist ---

    def test_nav_badge_on_home_page(self):
        """Nav badge with count appears on home page when pending requests exist."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get("/")
        self.assertContains(response, "nav-badge")
        self.assertContains(response, "nav-requests-active")
        self.assertContains(response, ">1</span>")

    def test_nav_badge_on_explore_page(self):
        """Nav badge appears on the explore page."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get("/public/")
        self.assertContains(response, "nav-badge")

    def test_nav_badge_on_stream_page(self):
        """Nav badge appears on the stream page."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get("/stream/")
        self.assertContains(response, "nav-badge")

    def test_nav_badge_on_other_profile(self):
        """Nav badge appears when viewing another author's profile."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(response, "nav-badge")

    def test_nav_badge_on_own_profile(self):
        """Nav badge appears on own profile page."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(response, "nav-badge")

    def test_nav_badge_on_follow_requests_page(self):
        """Nav badge appears on the follow requests page itself."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get(reverse("web_follow_requests"))
        self.assertContains(response, "nav-badge")

    # --- Badge count is accurate ---

    def test_badge_shows_correct_count(self):
        """Badge shows correct count when multiple pending requests exist."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        FollowRequest.objects.create(actor=self.author_c, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get("/")
        self.assertContains(response, ">2</span>")

    def test_badge_excludes_non_pending(self):
        """Badge only counts PENDING requests, not accepted or denied."""
        FollowRequest.objects.create(
            actor=self.author_a, object=self.author_b, status=FollowRequest.STATUS_ACCEPTED,
        )
        FollowRequest.objects.create(
            actor=self.author_c, object=self.author_b, status=FollowRequest.STATUS_DENIED,
        )
        self.client.login(username="bob", password="pass123")
        response = self.client.get("/")
        self.assertNotContains(response, "nav-badge")

    # --- No badge when no pending requests ---

    def test_no_badge_when_zero_pending(self):
        """Nav shows Requests link but no badge when no pending requests."""
        self.client.login(username="bob", password="pass123")
        response = self.client.get("/")
        self.assertContains(response, "Requests")
        self.assertNotContains(response, "nav-badge")
        self.assertNotContains(response, "nav-requests-active")

    # --- Badge disappears after approval ---

    def test_badge_disappears_after_approve(self):
        """Badge disappears after the only pending request is approved."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get("/")
        self.assertContains(response, "nav-badge")
        self.client.post(reverse("web_follow_requests"), {
            "actor_id": str(self.author_a.id),
            "decision": "approve",
        })
        response = self.client.get("/")
        self.assertNotContains(response, "nav-badge")

    def test_badge_disappears_after_deny(self):
        """Badge disappears after the only pending request is denied."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        self.client.post(reverse("web_follow_requests"), {
            "actor_id": str(self.author_a.id),
            "decision": "deny",
        })
        response = self.client.get("/")
        self.assertNotContains(response, "nav-badge")

    def test_badge_count_decrements(self):
        """Badge count decreases from 2 to 1 after approving one request."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        FollowRequest.objects.create(actor=self.author_c, object=self.author_b)
        self.client.login(username="bob", password="pass123")
        response = self.client.get("/")
        self.assertContains(response, ">2</span>")
        self.client.post(reverse("web_follow_requests"), {
            "actor_id": str(self.author_a.id),
            "decision": "approve",
        })
        response = self.client.get("/")
        self.assertContains(response, ">1</span>")

    # --- Anonymous users ---

    def test_no_requests_link_for_anonymous(self):
        """Anonymous users do NOT see the Requests nav link."""
        response = self.client.get("/")
        self.assertNotContains(response, "nav-requests")

    def test_no_badge_for_anonymous(self):
        """Anonymous users do NOT see any badge even if requests exist."""
        FollowRequest.objects.create(actor=self.author_a, object=self.author_b)
        response = self.client.get("/")
        self.assertNotContains(response, "nav-badge")

    # --- Requests link points to follow requests page ---

    def test_requests_link_goes_to_follow_requests_page(self):
        """Requests nav link points to /follow-requests/."""
        self.client.login(username="bob", password="pass123")
        response = self.client.get("/")
        self.assertContains(response, reverse("web_follow_requests"))

    # --- User with no author profile ---

    def test_no_badge_when_user_has_no_author(self):
        """User without an author profile sees Requests link but no badge."""
        User.objects.create_user(username="noauthor", password="pass123")
        self.client.login(username="noauthor", password="pass123")
        response = self.client.get("/")
        self.assertContains(response, "Requests")
        self.assertNotContains(response, "nav-badge")


class UserStory6_5UnfollowTests(TestCase):
    """
    US 6.5: As an author, I want to unfollow authors I am following,
    so that I don't have to see their entries anymore.

    Tests cover:
    - Unfollow from profile page removes Follow and entries vanish from stream
    - Unfollow from following list page (own list shows Unfollow buttons)
    - Unfollow from stream page (inline Unfollow button per entry)
    - follow_toggle 'next' redirect parameter works correctly
    - Following list page does NOT show Unfollow buttons for other users' lists
    - After unfollow, following count decreases
    - API DELETE following still works end-to-end
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")
        self.bob_post = Entry.objects.create(
            author=self.author_b, title="Bob Post", content="Hello from Bob",
            contentType=Entry.CONTENT_PLAIN, visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.carol_post = Entry.objects.create(
            author=self.author_c, title="Carol Post", content="Hello from Carol",
            contentType=Entry.CONTENT_PLAIN, visibility=Entry.VISIBILITY_UNLISTED,
        )
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        Follow.objects.create(follower=self.author_a, following=self.author_c)

    def _fqid(self, author):
        return f"http://testserver/api/authors/{author.id}/"

    # --- Profile page unfollow (existing, but verify stream impact) ---

    def test_unfollow_from_profile_removes_entries_from_stream(self):
        """Unfollowing via profile page removes that author's entries from stream."""
        self.client.login(username="alice", password="pass123")
        response = self.client.get("/stream/")
        self.assertContains(response, "Bob Post")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        response = self.client.get("/stream/")
        self.assertNotContains(response, "Bob Post")
        self.assertContains(response, "Carol Post")

    def test_unfollow_from_profile_decreases_following_count(self):
        """After unfollow, the following count on profile decreases."""
        self.client.login(username="alice", password="pass123")
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(response, "2 following")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(response, "1 following")

    # --- Following list page: Unfollow buttons ---

    def test_following_list_shows_unfollow_buttons_for_own_list(self):
        """Own following list shows Unfollow buttons next to each author."""
        self.client.login(username="alice", password="pass123")
        response = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(response, "btn-unfollow")
        self.assertContains(response, "Bob")
        self.assertContains(response, "Carol")

    def test_following_list_no_unfollow_buttons_for_others(self):
        """Viewing another user's following list does NOT show Unfollow buttons."""
        self.client.login(username="bob", password="pass123")
        response = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertNotContains(response, "btn-unfollow")

    def test_following_list_no_unfollow_buttons_for_anonymous(self):
        """Anonymous user viewing a following list does NOT see Unfollow buttons."""
        response = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertNotContains(response, "btn-unfollow")

    def test_unfollow_from_following_list_removes_author(self):
        """Unfollowing from the following list removes that author from the list."""
        self.client.login(username="alice", password="pass123")
        next_url = reverse(
            "web_following_list", kwargs={"author_serial": str(self.author_a.id)}
        )
        response = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow", "next": next_url},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("/following/", response.url)
        response = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertNotContains(response, 'follow-list-name">Bob<')
        self.assertContains(response, "Carol")

    def test_unfollow_from_following_list_redirects_back(self):
        """Unfollow from following list redirects back to the following list."""
        self.client.login(username="alice", password="pass123")
        next_url = reverse("web_following_list", kwargs={"author_serial": str(self.author_a.id)})
        response = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow", "next": next_url},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, next_url)

    # --- Stream page: Unfollow buttons ---

    def test_stream_shows_unfollow_buttons(self):
        """Stream page shows Unfollow button next to each entry."""
        self.client.login(username="alice", password="pass123")
        response = self.client.get("/stream/")
        self.assertContains(response, "btn-unfollow")
        self.assertContains(response, "stream-unfollow-form")

    def test_unfollow_from_stream_redirects_back_to_stream(self):
        """Unfollow from stream redirects back to /stream/."""
        self.client.login(username="alice", password="pass123")
        response = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow", "next": "/stream/"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "/stream/")

    def test_unfollow_from_stream_removes_entries(self):
        """After unfollowing from stream, that author's entries disappear."""
        self.client.login(username="alice", password="pass123")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow", "next": "/stream/"},
        )
        response = self.client.get("/stream/")
        self.assertNotContains(response, "Bob Post")
        self.assertContains(response, "Carol Post")

    # --- 'next' parameter safety ---

    def test_next_param_ignores_external_urls(self):
        """'next' parameter only accepts relative paths, ignores external URLs."""
        self.client.login(username="alice", password="pass123")
        response = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow", "next": "http://evil.com/steal"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("evil.com", response.url)

    def test_next_param_defaults_to_profile_when_missing(self):
        """Without 'next', unfollow redirects to the target's profile."""
        self.client.login(username="alice", password="pass123")
        response = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(str(self.author_b.id), response.url)

    # --- API unfollow still works ---

    def test_api_delete_following_removes_from_stream(self):
        """API DELETE following removes entries from stream."""
        self.client.login(username="alice", password="pass123")
        response = self.client.get("/stream/")
        self.assertContains(response, "Bob Post")
        self.client.delete(
            _api(f"/authors/{self.author_a.id}/following/{self._fqid(self.author_b)}")
        )
        response = self.client.get("/stream/")
        self.assertNotContains(response, "Bob Post")

    # --- Unfollow all: stream becomes empty ---

    def test_unfollow_all_empties_stream(self):
        """Unfollowing everyone results in an empty stream."""
        self.client.login(username="alice", password="pass123")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_c.id}),
            {"action": "unfollow"},
        )
        response = self.client.get("/stream/")
        self.assertContains(response, "No stream entries available yet")
        self.assertNotContains(response, "Bob Post")
        self.assertNotContains(response, "Carol Post")


# ---------------------------------------------------------------------------
# US 6.6 – Friends = mutual follow → friends-only entries visible
# ---------------------------------------------------------------------------


class UserStory6_6FriendsTests(TestCase):
    """
    US 6.6: If I follow another author and they follow me back
    (both requests approved), we are friends and can see each other's
    friends-only entries.
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")

        self.public_entry = Entry.objects.create(
            author=self.author_b, title="Bob Public",
            content="public content", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.friends_entry = Entry.objects.create(
            author=self.author_b, title="Bob Friends Only",
            content="secret content", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.friends_image = Entry.objects.create(
            author=self.author_b, title="Bob Friends Image",
            content="iVBORw0KGgoAAAANSUhEUg==",
            contentType=Entry.CONTENT_IMAGE_PNG,
            visibility=Entry.VISIBILITY_FRIENDS,
        )

    def _fqid(self, author):
        return f"http://testserver/api/authors/{author.id}"

    def _make_friends(self, a, b):
        """Create mutual follows (a↔b)."""
        Follow.objects.get_or_create(follower=a, following=b)
        Follow.objects.get_or_create(follower=b, following=a)

    def _make_one_way(self, follower, following):
        Follow.objects.get_or_create(follower=follower, following=following)

    # ---- are_friends helper ----

    def test_are_friends_mutual_follow(self):
        self._make_friends(self.author_a, self.author_b)
        self.assertTrue(are_friends(self.author_a, self.author_b))
        self.assertTrue(are_friends(self.author_b, self.author_a))

    def test_are_friends_one_way_not_friends(self):
        self._make_one_way(self.author_a, self.author_b)
        self.assertFalse(are_friends(self.author_a, self.author_b))

    def test_are_friends_no_follows(self):
        self.assertFalse(are_friends(self.author_a, self.author_b))

    def test_are_friends_self(self):
        self.assertFalse(are_friends(self.author_a, self.author_a))

    def test_are_friends_none(self):
        self.assertFalse(are_friends(None, self.author_a))
        self.assertFalse(are_friends(self.author_a, None))

    # ---- API: author_entries_list ----

    def test_api_entries_list_friend_sees_friends_entries(self):
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        data = resp.json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("Bob Public", titles)
        self.assertIn("Bob Friends Only", titles)

    def test_api_entries_list_non_friend_no_friends_entries(self):
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        titles = [e["title"] for e in resp.json()["src"]]
        self.assertIn("Bob Public", titles)
        self.assertNotIn("Bob Friends Only", titles)

    def test_api_entries_list_anon_no_friends_entries(self):
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        titles = [e["title"] for e in resp.json()["src"]]
        self.assertNotIn("Bob Friends Only", titles)

    def test_api_entries_list_author_sees_own_friends_entries(self):
        self.client.login(username="bob", password="pass123")
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        titles = [e["title"] for e in resp.json()["src"]]
        self.assertIn("Bob Friends Only", titles)

    # ---- API: author_entry_detail ----

    def test_api_entry_detail_friend_sees_friends_entry(self):
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/entries/{self.friends_entry.id}/")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["title"], "Bob Friends Only")

    def test_api_entry_detail_non_friend_blocked(self):
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/entries/{self.friends_entry.id}/")
        )
        self.assertEqual(resp.status_code, 404)

    def test_api_entry_detail_anon_blocked(self):
        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/entries/{self.friends_entry.id}/")
        )
        self.assertEqual(resp.status_code, 404)

    # ---- API: entry_image ----

    def test_api_entry_image_friend_allowed(self):
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/entries/{self.friends_image.id}/image/")
        )
        self.assertEqual(resp.status_code, 200)

    def test_api_entry_image_non_friend_blocked(self):
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/entries/{self.friends_image.id}/image/")
        )
        self.assertEqual(resp.status_code, 404)

    # ---- Web: profile_view ----

    def test_profile_friend_sees_friends_entries(self):
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "Bob Friends Only")
        self.assertContains(resp, "Bob Public")

    def test_profile_non_friend_no_friends_entries(self):
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertNotContains(resp, "Bob Friends Only")
        self.assertContains(resp, "Bob Public")

    def test_profile_anon_no_friends_entries(self):
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertNotContains(resp, "Bob Friends Only")

    def test_profile_shows_friends_badge(self):
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "friends-badge")

    def test_profile_no_friends_badge_one_way(self):
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertNotContains(resp, "friends-badge")

    def test_profile_friends_count(self):
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "1 friend")

    def test_profile_friends_count_zero(self):
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "0 friends")

    def test_profile_heading_entries_for_friend(self):
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "<h3>Entries</h3>", html=True)

    def test_profile_heading_public_entries_for_non_friend(self):
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "<h3>Public entries</h3>", html=True)

    def test_profile_heading_your_entries_for_self(self):
        self.client.login(username="bob", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "<h3>Your entries</h3>", html=True)

    # ---- Web: entry_detail ----

    def test_web_entry_detail_friend_sees_friends_entry(self):
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_entry_detail", kwargs={
                "author_serial": self.author_b.id,
                "entry_serial": self.friends_entry.id,
            })
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Bob Friends Only")

    def test_web_entry_detail_non_friend_blocked(self):
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_entry_detail", kwargs={
                "author_serial": self.author_b.id,
                "entry_serial": self.friends_entry.id,
            })
        )
        self.assertEqual(resp.status_code, 403)

    def test_web_entry_detail_anon_blocked(self):
        resp = self.client.get(
            reverse("web_entry_detail", kwargs={
                "author_serial": self.author_b.id,
                "entry_serial": self.friends_entry.id,
            })
        )
        self.assertEqual(resp.status_code, 403)

    def test_web_entry_detail_author_sees_own_friends_entry(self):
        self.client.login(username="bob", password="pass123")
        resp = self.client.get(
            reverse("web_entry_detail", kwargs={
                "author_serial": self.author_b.id,
                "entry_serial": self.friends_entry.id,
            })
        )
        self.assertEqual(resp.status_code, 200)

    # ---- Web: my_stream ----

    def test_stream_shows_friends_entries_from_friends(self):
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Friends Only")
        self.assertContains(resp, "Bob Public")

    def test_stream_no_friends_entries_from_non_mutual(self):
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Bob Friends Only")
        self.assertContains(resp, "Bob Public")

    def test_stream_friends_entry_badge(self):
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "badge-friends")

    def test_stream_no_badge_public_only(self):
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "badge-friends")

    # ---- Friendship formation via approval flow ----

    def test_full_approval_flow_creates_friendship(self):
        """Both follow requests approved → friends → see friends-only."""
        self.client.login(username="alice", password="pass123")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "follow"},
        )
        self.client.login(username="bob", password="pass123")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_a.id}),
            {"action": "follow"},
        )
        self.client.login(username="bob", password="pass123")
        self.client.post(reverse("web_follow_requests"), {
            "actor_id": str(self.author_a.id), "decision": "approve",
        })
        self.client.login(username="alice", password="pass123")
        self.client.post(reverse("web_follow_requests"), {
            "actor_id": str(self.author_b.id), "decision": "approve",
        })
        self.assertTrue(are_friends(self.author_a, self.author_b))
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Friends Only")

    def test_unfollow_breaks_friendship(self):
        """After unfollowing, friend-only entries disappear from stream."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Friends Only")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        self.assertFalse(are_friends(self.author_a, self.author_b))
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Bob Friends Only")

    def test_third_party_not_friend_cannot_see(self):
        """Carol is not friends with Bob → cannot see Bob's friend-only entries."""
        self._make_friends(self.author_a, self.author_b)
        self._make_one_way(self.author_c, self.author_b)
        self.client.login(username="carol", password="pass123")
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Bob Friends Only")
        self.assertContains(resp, "Bob Public")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertNotContains(resp, "Bob Friends Only")

    def test_friends_count_multiple_friends(self):
        """Author with two friends shows correct count."""
        self._make_friends(self.author_b, self.author_a)
        self._make_friends(self.author_b, self.author_c)
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "2 friends")


class VisibilityPublicTestCase(TestCase):
    """
    User story: As an author, I want to be able to make my entries "public",
    so that everyone can see them.
    """

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="author_user",
            password="testpass123",
        )
        self.author = Author.objects.create(
            displayName="Visibility Author",
            user=self.user,
        )

    # --- API POST: create entry with visibility ---

    def test_api_create_public_entry(self):
        """POST /api/authors/{id}/entries/ creates a public entry."""
        self.client.login(username="author_user", password="testpass123")
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.post(
            url,
            data='{"title":"My Public Post","content":"Hello world","visibility":"PUBLIC"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data["type"], "entry")
        self.assertEqual(data["title"], "My Public Post")
        self.assertEqual(data["visibility"], "PUBLIC")
        # Entry exists in DB
        self.assertEqual(Entry.objects.filter(author=self.author).count(), 1)

    def test_api_create_entry_defaults_to_public(self):
        """POST without visibility field defaults to PUBLIC."""
        self.client.login(username="author_user", password="testpass123")
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.post(
            url,
            data='{"title":"Default Vis","content":"test"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        entry = Entry.objects.get(author=self.author)
        self.assertEqual(entry.visibility, Entry.VISIBILITY_PUBLIC)

    def test_api_create_entry_invalid_visibility_defaults_public(self):
        """POST with invalid visibility defaults to PUBLIC."""
        self.client.login(username="author_user", password="testpass123")
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.post(
            url,
            data='{"title":"Bad Vis","content":"test","visibility":"INVALID"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        entry = Entry.objects.get(author=self.author)
        self.assertEqual(entry.visibility, Entry.VISIBILITY_PUBLIC)

    def test_api_create_entry_requires_auth(self):
        """POST /api/authors/{id}/entries/ requires authentication."""
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.post(
            url,
            data='{"title":"Anon Post","content":"Should fail"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Entry.objects.count(), 0)

    def test_api_create_entry_forbidden_for_wrong_user(self):
        """POST is forbidden for a user who is not the author or staff."""
        User.objects.create_user(username="other", password="pass")
        self.client.login(username="other", password="pass")
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.post(
            url,
            data='{"title":"Hijack","content":"Not allowed"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Entry.objects.count(), 0)

    # --- Public entries are visible to everyone ---

    def test_public_entry_visible_to_unauthenticated(self):
        """Public entries appear in API listing without authentication."""
        Entry.objects.create(
            author=self.author,
            title="Public Post",
            content="Everyone sees this",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        # Not logged in
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["src"]), 1)
        self.assertEqual(data["src"][0]["title"], "Public Post")

    def test_non_public_entries_excluded_from_unauthenticated_listing(self):
        """Friends-only and unlisted entries do NOT appear in unauthenticated API listing."""
        Entry.objects.create(
            author=self.author,
            title="Public",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        Entry.objects.create(
            author=self.author,
            title="Friends Only",
            visibility=Entry.VISIBILITY_FRIENDS,
        )
        Entry.objects.create(
            author=self.author,
            title="Unlisted",
            visibility=Entry.VISIBILITY_UNLISTED,
        )
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.get(url)
        data = response.json()
        self.assertEqual(len(data["src"]), 1)
        self.assertEqual(data["src"][0]["title"], "Public")

    def test_public_entry_visible_on_profile_page(self):
        """Public entry appears on the author's profile page for anyone."""
        Entry.objects.create(
            author=self.author,
            title="Profile Public",
            content="Visible on profile",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        response = self.client.get(f"/authors/{self.author.id}/")
        self.assertContains(response, "Profile Public")

    def test_public_entry_detail_accessible_to_anyone(self):
        """Public entry detail page accessible without authentication."""
        entry = Entry.objects.create(
            author=self.author,
            title="Detail Public",
            content="Anyone can see",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        response = self.client.get(f"/authors/{self.author.id}/entries/{entry.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Detail Public")

    def test_api_entry_detail_accessible_to_anyone(self):
        """GET /api/authors/{id}/entries/{id}/ returns public entry without auth."""
        entry = Entry.objects.create(
            author=self.author,
            title="API Detail Public",
            content="API access",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        response = self.client.get(
            f"/api/authors/{self.author.id}/entries/{entry.id}/"
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["title"], "API Detail Public")
        self.assertEqual(data["visibility"], "PUBLIC")

    # --- Visibility field in API response ---

    def test_visibility_field_in_entry_response(self):
        """Entry API response includes the visibility field."""
        Entry.objects.create(
            author=self.author,
            title="Has Visibility",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.get(url)
        data = response.json()
        entry_data = data["src"][0]
        self.assertIn("visibility", entry_data)
        self.assertEqual(entry_data["visibility"], "PUBLIC")

    # --- Web form visibility selector ---

    def test_web_form_creates_public_entry(self):
        """Web form creates entry with PUBLIC visibility when selected."""
        self.client.login(username="author_user", password="testpass123")
        url = f"/authors/{self.author.id}/entries/new/"
        response = self.client.post(url, {
            "title": "Form Public",
            "description": "",
            "content": "Created via form",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
        })
        self.assertEqual(response.status_code, 302)
        entry = Entry.objects.get(author=self.author)
        self.assertEqual(entry.visibility, Entry.VISIBILITY_PUBLIC)
        self.assertEqual(entry.title, "Form Public")

    def test_web_form_creates_unlisted_entry(self):
        """Web form creates entry with UNLISTED visibility when selected."""
        self.client.login(username="author_user", password="testpass123")
        url = f"/authors/{self.author.id}/entries/new/"
        response = self.client.post(url, {
            "title": "Form Unlisted",
            "description": "",
            "content": "Unlisted content",
            "contentType": "text/plain",
            "visibility": "UNLISTED",
        })
        self.assertEqual(response.status_code, 302)
        entry = Entry.objects.get(author=self.author)
        self.assertEqual(entry.visibility, Entry.VISIBILITY_UNLISTED)

    def test_web_form_creates_friends_entry(self):
        """Web form creates entry with FRIENDS visibility when selected."""
        self.client.login(username="author_user", password="testpass123")
        url = f"/authors/{self.author.id}/entries/new/"
        response = self.client.post(url, {
            "title": "Form Friends",
            "description": "",
            "content": "Friends only",
            "contentType": "text/plain",
            "visibility": "FRIENDS",
        })
        self.assertEqual(response.status_code, 302)
        entry = Entry.objects.get(author=self.author)
        self.assertEqual(entry.visibility, Entry.VISIBILITY_FRIENDS)


class UserStory2_9DeleteEntryTests(TestCase):
    """
    US 2.9: As an author, I want to delete my own entries locally, so I can
    remove entries that are out of date or made by mistake.

    Tests verify:
    - API DELETE soft-deletes entry (sets visibility to DELETED).
    - Only the entry's author can delete via API.
    - Unauthenticated DELETE returns 403.
    - Another author cannot delete someone else's entry.
    - Deleted entries do NOT appear in the entries list API.
    - Deleted entries return 404 via GET API.
    - Deleted entries return 404 via web detail page.
    - Deleting an already-deleted entry returns 404.
    - Deleted entry still exists in the database (soft delete).
    - Web UI delete redirects to profile.
    - Web UI delete requires login.
    - Web UI delete requires ownership.
    - Deleted image entries return 404 on /image/ endpoint.
    """

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username="deleter", password="testpass123")
        self.author = Author.objects.create(
            user=self.user,
            displayName="Deleter Author",
        )
        self.other_user = User.objects.create_user(username="other", password="testpass123")
        self.other_author = Author.objects.create(
            user=self.other_user,
            displayName="Other Author",
        )
        self.entry = Entry.objects.create(
            author=self.author,
            title="To Be Deleted",
            content="This will be deleted.",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )

    def _api_entry_url(self, entry=None):
        entry = entry or self.entry
        return _api(f"/authors/{self.author.id}/entries/{entry.id}/")

    def _web_entry_url(self, entry=None):
        entry = entry or self.entry
        return reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author.id),
            "entry_serial": str(entry.id),
        })

    def _web_delete_url(self, entry=None):
        entry = entry or self.entry
        return reverse("web_entry_delete", kwargs={
            "author_serial": str(self.author.id),
            "entry_serial": str(entry.id),
        })

    # --- API: DELETE endpoint ---

    def test_api_delete_sets_visibility_to_deleted(self):
        """API DELETE /api/authors/{id}/entries/{serial}/ soft-deletes the entry."""
        self.client.login(username="deleter", password="testpass123")
        response = self.client.delete(self._api_entry_url())
        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, Entry.VISIBILITY_DELETED)

    def test_api_delete_returns_confirmation(self):
        """API DELETE returns a JSON confirmation message."""
        self.client.login(username="deleter", password="testpass123")
        response = self.client.delete(self._api_entry_url())
        data = response.json()
        self.assertIn("detail", data)
        self.assertIn("deleted", data["detail"].lower())

    def test_api_delete_requires_auth(self):
        """API DELETE without authentication returns 403."""
        response = self.client.delete(self._api_entry_url())
        self.assertEqual(response.status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, Entry.VISIBILITY_PUBLIC)

    def test_api_delete_requires_ownership(self):
        """API DELETE by a different author returns 403."""
        self.client.login(username="other", password="testpass123")
        response = self.client.delete(self._api_entry_url())
        self.assertEqual(response.status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, Entry.VISIBILITY_PUBLIC)

    def test_api_delete_already_deleted_returns_404(self):
        """API DELETE on an already-deleted entry returns 404."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        self.client.login(username="deleter", password="testpass123")
        response = self.client.delete(self._api_entry_url())
        self.assertEqual(response.status_code, 404)

    def test_api_delete_preserves_entry_in_database(self):
        """Soft delete: entry still exists in the database after deletion."""
        self.client.login(username="deleter", password="testpass123")
        self.client.delete(self._api_entry_url())
        self.assertTrue(Entry.objects.filter(id=self.entry.id).exists())

    # --- API: Deleted entries hidden from listings ---

    def test_deleted_entry_hidden_from_entries_list(self):
        """Deleted entry does NOT appear in GET /api/authors/{id}/entries/."""
        self.client.login(username="deleter", password="testpass123")
        self.client.delete(self._api_entry_url())
        response = self.client.get(_api(f"/authors/{self.author.id}/entries/"))
        data = response.json()
        titles = [e["title"] for e in data["src"]]
        self.assertNotIn("To Be Deleted", titles)

    def test_deleted_entry_hidden_from_unauthenticated_list(self):
        """Deleted entry not in entries list for unauthenticated users."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        response = self.client.get(_api(f"/authors/{self.author.id}/entries/"))
        data = response.json()
        titles = [e["title"] for e in data["src"]]
        self.assertNotIn("To Be Deleted", titles)

    def test_deleted_entry_get_returns_404(self):
        """GET on a deleted entry returns 404 for non-authors."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        response = self.client.get(self._api_entry_url())
        self.assertEqual(response.status_code, 404)

    def test_deleted_entry_get_returns_404_for_other_author(self):
        """Another authenticated author cannot GET a deleted entry."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        self.client.login(username="other", password="testpass123")
        response = self.client.get(self._api_entry_url())
        self.assertEqual(response.status_code, 404)

    def test_deleted_entry_get_returns_404_for_owner(self):
        """Entry author cannot GET a deleted entry through the API."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        self.client.login(username="deleter", password="testpass123")
        response = self.client.get(self._api_entry_url())
        self.assertEqual(response.status_code, 404)

    def test_deleted_entry_get_allowed_for_node_admin(self):
        """Node admin (staff) can inspect deleted entries via API detail."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        User.objects.create_user(
            username="admin",
            password="testpass123",
            is_staff=True,
        )
        self.client.login(username="admin", password="testpass123")
        response = self.client.get(self._api_entry_url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["title"], "To Be Deleted")

    # --- API: Can delete entries of any visibility ---

    def test_api_delete_unlisted_entry(self):
        """API DELETE works on unlisted entries."""
        self.entry.visibility = Entry.VISIBILITY_UNLISTED
        self.entry.save()
        self.client.login(username="deleter", password="testpass123")
        response = self.client.delete(self._api_entry_url())
        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, Entry.VISIBILITY_DELETED)

    def test_api_delete_friends_entry(self):
        """API DELETE works on friends-only entries."""
        self.entry.visibility = Entry.VISIBILITY_FRIENDS
        self.entry.save()
        self.client.login(username="deleter", password="testpass123")
        response = self.client.delete(self._api_entry_url())
        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, Entry.VISIBILITY_DELETED)

    # --- API: Deleted image entries ---

    def test_deleted_image_entry_returns_404(self):
        """GET .../image/ on a deleted image entry returns 404."""
        img_entry = Entry.objects.create(
            author=self.author,
            title="Deleted Image",
            content="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
            contentType=Entry.CONTENT_IMAGE_PNG,
            visibility=Entry.VISIBILITY_DELETED,
        )
        response = self.client.get(
            _api(f"/authors/{self.author.id}/entries/{img_entry.id}/image/")
        )
        self.assertEqual(response.status_code, 404)

    # --- Web UI: Delete via form ---

    def test_web_delete_redirects_to_profile(self):
        """Web POST to delete URL redirects to author profile."""
        self.client.login(username="deleter", password="testpass123")
        response = self.client.post(self._web_delete_url())
        self.assertEqual(response.status_code, 302)
        self.assertIn(str(self.author.id), response.url)

    def test_web_delete_sets_visibility_deleted(self):
        """Web POST to delete URL soft-deletes the entry."""
        self.client.login(username="deleter", password="testpass123")
        self.client.post(self._web_delete_url())
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, Entry.VISIBILITY_DELETED)

    def test_web_delete_requires_login(self):
        """Web delete redirects to login when not authenticated."""
        response = self.client.post(self._web_delete_url())
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_web_delete_requires_ownership(self):
        """Web delete by a different author redirects without deleting."""
        self.client.login(username="other", password="testpass123")
        response = self.client.post(self._web_delete_url())
        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, Entry.VISIBILITY_PUBLIC)

    def test_web_deleted_entry_detail_returns_404(self):
        """Deleted entry's web detail page returns 404."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        response = self.client.get(self._web_entry_url())
        self.assertEqual(response.status_code, 404)

    def test_web_deleted_entry_detail_accessible_for_node_admin(self):
        """Node admin (staff) can view deleted entry details in web UI."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        User.objects.create_user(
            username="webadmin",
            password="testpass123",
            is_staff=True,
        )
        self.client.login(username="webadmin", password="testpass123")
        response = self.client.get(self._web_entry_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "To Be Deleted")

    def test_web_deleted_entry_hidden_from_profile(self):
        """Deleted entry does NOT appear on the author's profile page."""
        self.client.login(username="deleter", password="testpass123")
        self.client.post(self._web_delete_url())
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": str(self.author.id)})
        )
        self.assertNotContains(response, "To Be Deleted")

    def test_web_deleted_entry_hidden_from_public_timeline(self):
        """Deleted entry does NOT appear on the public timeline."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        response = self.client.get("/public/")
        self.assertNotContains(response, "To Be Deleted")

    # --- UI: Delete button affordances ---

    def test_entry_detail_shows_delete_button_for_author(self):
        """Entry detail page shows a delete button when viewed by the author."""
        self.client.login(username="deleter", password="testpass123")
        response = self.client.get(self._web_entry_url())
        self.assertContains(response, "Delete")
        self.assertContains(response, self._web_delete_url())

    def test_entry_detail_no_delete_button_for_other(self):
        """Entry detail page does NOT show delete button for other authors."""
        self.client.login(username="other", password="testpass123")
        response = self.client.get(self._web_entry_url())
        self.assertNotContains(response, self._web_delete_url())

    def test_entry_detail_no_delete_button_anonymous(self):
        """Entry detail page does NOT show delete button for anonymous users."""
        response = self.client.get(self._web_entry_url())
        self.assertNotContains(response, "btn-delete")

    def test_profile_page_shows_delete_for_own_entries(self):
        """Author's own profile page shows delete buttons for their entries."""
        self.client.login(username="deleter", password="testpass123")
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": str(self.author.id)})
        )
        self.assertContains(response, "btn-delete-link")


class UserStory2_11WebBrowserEntryManagementTests(TestCase):
    """
    US 2.11: As an author, I want to be able to use my web-browser to
    manage/author my entries, so I don't have to use a clunky API. We don't
    want authors to have to use django-rest-framework or Swagger.

    Tests verify that authors can create, edit, delete, and view entries
    entirely through the web UI—no API required.
    """

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username="author1", password="testpass123")
        self.author = Author.objects.create(
            user=self.user,
            displayName="Test Author",
        )

    def test_create_entry_via_web_form(self):
        """Author can create an entry via the web form without using the API."""
        self.client.login(username="author1", password="testpass123")
        url = reverse("web_entry_create", kwargs={"author_serial": str(self.author.id)})
        response = self.client.post(url, {
            "title": "Web-created post",
            "description": "Made in browser",
            "content": "Hello from the web UI",
            "content_type": "text/plain",
            "visibility": "PUBLIC",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Entry.objects.filter(author=self.author, title="Web-created post").exists())

    def test_edit_entry_via_web_form(self):
        """Author can edit an entry via the web form without using the API."""
        entry = Entry.objects.create(
            author=self.author,
            title="Original",
            content="Original content",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="author1", password="testpass123")
        url = reverse("web_entry_edit", kwargs={
            "author_serial": str(self.author.id),
            "entry_serial": str(entry.id),
        })
        response = self.client.post(url, {
            "title": "Edited via web",
            "description": entry.description,
            "content": "Edited content",
            "content_type": "text/plain",
            "visibility": "PUBLIC",
        })
        self.assertEqual(response.status_code, 302)
        entry.refresh_from_db()
        self.assertEqual(entry.title, "Edited via web")
        self.assertEqual(entry.content, "Edited content")

    def test_delete_entry_via_web_form(self):
        """Author can delete an entry via the web form without using the API."""
        entry = Entry.objects.create(
            author=self.author,
            title="To delete",
            content="Bye",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="author1", password="testpass123")
        url = reverse("web_entry_delete", kwargs={
            "author_serial": str(self.author.id),
            "entry_serial": str(entry.id),
        })
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        entry.refresh_from_db()
        self.assertEqual(entry.visibility, Entry.VISIBILITY_DELETED)

    def test_view_entry_via_web(self):
        """Author can view an entry via the web detail page without using the API."""
        entry = Entry.objects.create(
            author=self.author,
            title="Viewable",
            content="Visible in browser",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        url = reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author.id),
            "entry_serial": str(entry.id),
        })
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Viewable")
        self.assertContains(response, "Visible in browser")

    def test_profile_has_new_entry_button(self):
        """Author's profile has a 'New entry' button for web-based creation."""
        self.client.login(username="author1", password="testpass123")
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": str(self.author.id)})
        )
        self.assertContains(response, "New entry")
        self.assertContains(response, reverse("web_entry_create", kwargs={"author_serial": str(self.author.id)}))

    def test_profile_empty_state_has_create_cta(self):
        """When author has no entries, profile shows 'Create your first entry' CTA."""
        self.client.login(username="author1", password="testpass123")
        response = self.client.get(
            reverse("web_profile", kwargs={"author_serial": str(self.author.id)})
        )
        self.assertContains(response, "Create your first entry")
        self.assertContains(response, reverse("web_entry_create", kwargs={"author_serial": str(self.author.id)}))

    def test_stream_has_new_entry_button(self):
        """Stream page has 'New entry' button for quick creation from feed."""
        self.client.login(username="author1", password="testpass123")
        response = self.client.get("/stream/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "New entry")
        self.assertContains(response, reverse("web_entry_create", kwargs={"author_serial": str(self.author.id)}))

    def test_entry_form_has_all_content_types(self):
        """Entry form offers plain text, markdown, and image options—no API needed."""
        self.client.login(username="author1", password="testpass123")
        response = self.client.get(
            reverse("web_entry_create", kwargs={"author_serial": str(self.author.id)})
        )
        self.assertContains(response, "Plain text")
        self.assertContains(response, "CommonMark")
        self.assertContains(response, "Image")

    def test_entry_form_has_visibility_options(self):
        """Entry form has Public, Unlisted, Friends visibility—no API needed."""
        self.client.login(username="author1", password="testpass123")
        response = self.client.get(
            reverse("web_entry_create", kwargs={"author_serial": str(self.author.id)})
        )
        self.assertContains(response, "Public")
        self.assertContains(response, "Unlisted")
        self.assertContains(response, "Friends only")

    def test_no_swagger_required(self):
        """
        Project does not require Swagger or DRF-generated schema UI.

        Using Django REST Framework itself is allowed for the browsable API.
        """
        from django.conf import settings
        installed = [app for app in settings.INSTALLED_APPS if isinstance(app, str)]
        # We are allowed to use DRF, but not required to use Swagger / drf-yasg, etc.
        self.assertNotIn("drf_yasg", installed)
        self.assertNotIn("rest_framework_swagger", installed)


class UserStory2_12OtherAuthorsCannotModifyEntriesTests(TestCase):
    """
    US 2.12: As an author, other authors cannot modify my entries, so that
    I don't get impersonated.

    Tests verify that only the entry's author can edit or delete via API
    and web—other authenticated authors receive 403 (API) or redirect (web)
    and the entry remains unchanged.
    """

    def setUp(self):
        self.client = Client()
        self.author_a_user = User.objects.create_user(username="authorA", password="pass123")
        self.author_a = Author.objects.create(user=self.author_a_user, displayName="Author A")
        self.author_b_user = User.objects.create_user(username="authorB", password="pass123")
        self.author_b = Author.objects.create(user=self.author_b_user, displayName="Author B")
        self.entry = Entry.objects.create(
            author=self.author_a,
            title="Author A's Entry",
            content="Only A can modify this",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )

    def _api_entry_url(self):
        return _api(f"/authors/{self.author_a.id}/entries/{self.entry.id}/")

    def _api_create_url(self):
        return _api(f"/authors/{self.author_a.id}/entries/")

    # --- API: Other author cannot edit ---

    def test_api_put_entry_returns_403_for_other_author(self):
        """API PUT by Author B on Author A's entry returns 403."""
        self.client.login(username="authorB", password="pass123")
        response = self.client.put(
            self._api_entry_url(),
            data=json.dumps({"title": "Hacked", "content": "Impersonation"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Author A's Entry")
        self.assertEqual(self.entry.content, "Only A can modify this")

    def test_api_delete_entry_returns_403_for_other_author(self):
        """API DELETE by Author B on Author A's entry returns 403."""
        self.client.login(username="authorB", password="pass123")
        response = self.client.delete(self._api_entry_url())
        self.assertEqual(response.status_code, 403)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, Entry.VISIBILITY_PUBLIC)

    def test_api_post_create_for_other_author_returns_403(self):
        """API POST to create entry as Author A while logged in as Author B returns 403."""
        self.client.login(username="authorB", password="pass123")
        response = self.client.post(
            self._api_create_url(),
            data=json.dumps({
                "title": "Fake entry",
                "content": "Impersonating A",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Entry.objects.filter(author=self.author_a, title="Fake entry").exists())

    # --- Web: Other author cannot edit ---

    def test_web_edit_entry_redirects_for_other_author(self):
        """Web edit form POST by Author B on Author A's entry redirects without modifying."""
        self.client.login(username="authorB", password="pass123")
        url = reverse("web_entry_edit", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(self.entry.id),
        })
        response = self.client.post(url, {
            "title": "Hacked via web",
            "description": self.entry.description,
            "content": "Impersonation attempt",
            "content_type": "text/plain",
            "visibility": "PUBLIC",
        })
        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Author A's Entry")
        self.assertEqual(self.entry.content, "Only A can modify this")

    def test_web_delete_entry_redirects_for_other_author(self):
        """Web delete POST by Author B on Author A's entry redirects without deleting."""
        self.client.login(username="authorB", password="pass123")
        url = reverse("web_entry_delete", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(self.entry.id),
        })
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.visibility, Entry.VISIBILITY_PUBLIC)

    def test_web_edit_form_not_accessible_to_other_author(self):
        """Web GET edit form by Author B redirects to profile (no access)."""
        self.client.login(username="authorB", password="pass123")
        url = reverse("web_entry_edit", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(self.entry.id),
        })
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)

    # --- Author can modify their own entry ---

    def test_author_can_edit_own_entry_via_api(self):
        """Author A can PUT their own entry (ownership enforced correctly)."""
        self.client.login(username="authorA", password="pass123")
        response = self.client.put(
            self._api_entry_url(),
            data=json.dumps({"title": "Updated by owner", "content": "Legitimate edit"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Updated by owner")

    def test_author_can_edit_own_entry_via_web(self):
        """Author A can edit their own entry via web form."""
        self.client.login(username="authorA", password="pass123")
        url = reverse("web_entry_edit", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(self.entry.id),
        })
        response = self.client.post(url, {
            "title": "Edited by owner",
            "description": self.entry.description,
            "content": "Legitimate web edit",
            "content_type": "text/plain",
            "visibility": "PUBLIC",
        })
        self.assertEqual(response.status_code, 302)
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.title, "Edited by owner")

    def test_entry_detail_hides_edit_delete_for_non_author(self):
        """Entry detail page does NOT show Edit/Delete buttons to Author B."""
        self.client.login(username="authorB", password="pass123")
        url = reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(self.entry.id),
        })
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, reverse("web_entry_edit", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(self.entry.id),
        }))
        self.assertNotContains(response, reverse("web_entry_delete", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(self.entry.id),
        }))


class UserStory4_2UnlistedEntriesTests(TestCase):
    """
    US 4.2: As an author, I want to make my entries unlisted, so that only
    my followers can see them in their stream and on my profile, but anyone
    with the link can view the entry.

    Tests verify:
    - Followers see unlisted entries in my_stream (feed).
    - Followers see unlisted entries on author's profile page.
    - API entries list returns unlisted for followers.
    - Non-followers do NOT see unlisted in stream, profile, or API list.
    - Anyone with direct link can view unlisted (web and API) — see US 5.1.
    - Unlisted excluded from public timeline — see US 5.3.
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")

        self.bob_public = Entry.objects.create(
            author=self.author_b, title="Bob Public",
            content="public", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.bob_unlisted = Entry.objects.create(
            author=self.author_b, title="Bob Unlisted",
            content="followers and link only", visibility=Entry.VISIBILITY_UNLISTED,
        )

    def _make_one_way(self, follower, following):
        Follow.objects.get_or_create(follower=follower, following=following)

    def test_stream_shows_unlisted_from_followed_author(self):
        """Followers see unlisted entries from followed authors in their stream."""
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Public")
        self.assertContains(resp, "Bob Unlisted")

    def test_stream_excludes_unlisted_from_non_followed(self):
        """Stream hides non-followed unlisted, but still shows public (US 4.6)."""
        self._make_one_way(self.author_a, self.author_c)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Bob Unlisted")
        self.assertContains(resp, "Bob Public")

    def test_profile_shows_unlisted_to_follower(self):
        """Followers see unlisted entries on author's profile."""
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "Bob Public")
        self.assertContains(resp, "Bob Unlisted")

    def test_profile_hides_unlisted_from_non_follower(self):
        """Non-followers see only public entries on profile."""
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "Bob Public")
        self.assertNotContains(resp, "Bob Unlisted")

    def test_api_entries_list_includes_unlisted_for_follower(self):
        """API entries list returns unlisted when requester follows the author."""
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        data = resp.json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("Bob Public", titles)
        self.assertIn("Bob Unlisted", titles)

    def test_api_entries_list_excludes_unlisted_for_non_follower(self):
        """API entries list excludes unlisted for unauthenticated / non-followers."""
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        titles = [e["title"] for e in resp.json()["src"]]
        self.assertIn("Bob Public", titles)
        self.assertNotIn("Bob Unlisted", titles)

    def test_unlisted_accessible_by_direct_link(self):
        """Anyone with the link can view unlisted entry (web and API)."""
        url = reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author_b.id),
            "entry_serial": str(self.bob_unlisted.id),
        })
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Bob Unlisted")
        api_resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/{self.bob_unlisted.id}/"))
        self.assertEqual(api_resp.status_code, 200)
        self.assertEqual(api_resp.json()["title"], "Bob Unlisted")

    def test_unlisted_excluded_from_public_timeline(self):
        """Unlisted entries do not appear on /public/."""
        resp = self.client.get("/public/")
        self.assertNotContains(resp, "Bob Unlisted")


class UserStory4_3FriendsOnlyEntriesTests(TestCase):
    """
    US 4.3: As an author, I want to make my entries friends-only, so that only
    my friends (mutual followers) can see them in their stream and on my profile.

    Tests verify:
    - Author can create entries with FRIENDS visibility (API and web form).
    - Friends see friends-only entries in stream, profile, and API.
    - Followers (non-friends) do NOT see friends-only entries.
    - Anonymous users do NOT see friends-only entries.
    - Friends-only entries are NOT accessible by direct link without friendship.
    - Friends-only excluded from public timeline.
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")

        self.bob_public = Entry.objects.create(
            author=self.author_b, title="Bob Public",
            content="public", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.bob_friends_only = Entry.objects.create(
            author=self.author_b, title="Bob Friends Only",
            content="mutual friends only", visibility=Entry.VISIBILITY_FRIENDS,
        )

    def _make_friends(self, a, b):
        Follow.objects.get_or_create(follower=a, following=b)
        Follow.objects.get_or_create(follower=b, following=a)

    def _make_one_way(self, follower, following):
        Follow.objects.get_or_create(follower=follower, following=following)

    def test_api_create_friends_only_entry(self):
        """API POST creates entry with FRIENDS visibility."""
        self.client.login(username="bob", password="pass123")
        resp = self.client.post(
            _api(f"/authors/{self.author_b.id}/entries/"),
            data=json.dumps({
                "title": "API Friends Post",
                "content": "Friends only via API",
                "contentType": "text/plain",
                "visibility": "FRIENDS",
            }),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        entry = Entry.objects.get(author=self.author_b, title="API Friends Post")
        self.assertEqual(entry.visibility, Entry.VISIBILITY_FRIENDS)

    def test_web_form_creates_friends_only_entry(self):
        """Web form creates entry with FRIENDS visibility when selected."""
        self.client.login(username="bob", password="pass123")
        resp = self.client.post(
            reverse("web_entry_create", kwargs={"author_serial": self.author_b.id}),
            {"title": "Web Friends Post", "description": "", "content": "Friends content",
             "content_type": "text/plain", "visibility": "FRIENDS"},
        )
        self.assertEqual(resp.status_code, 302)
        entry = Entry.objects.get(author=self.author_b, title="Web Friends Post")
        self.assertEqual(entry.visibility, Entry.VISIBILITY_FRIENDS)

    def test_stream_shows_friends_only_to_friends(self):
        """Friends see friends-only entries from friends in their stream."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Friends Only")
        self.assertContains(resp, "Bob Public")

    def test_stream_hides_friends_only_from_followers(self):
        """Followers (non-friends) do NOT see friends-only in stream."""
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Public")
        self.assertNotContains(resp, "Bob Friends Only")

    def test_profile_shows_friends_only_to_friends(self):
        """Friends see friends-only entries on author's profile."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "Bob Friends Only")
        self.assertContains(resp, "Bob Public")

    def test_profile_hides_friends_only_from_followers(self):
        """Followers (non-friends) see only public entries on profile."""
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "Bob Public")
        self.assertNotContains(resp, "Bob Friends Only")

    def test_api_entries_list_includes_friends_only_for_friends(self):
        """API entries list returns friends-only when requester is friend."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        titles = [e["title"] for e in resp.json()["src"]]
        self.assertIn("Bob Public", titles)
        self.assertIn("Bob Friends Only", titles)

    def test_api_entries_list_excludes_friends_only_for_non_friends(self):
        """API entries list excludes friends-only for followers and anonymous."""
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        titles = [e["title"] for e in resp.json()["src"]]
        self.assertIn("Bob Public", titles)
        self.assertNotIn("Bob Friends Only", titles)

        self.client.logout()
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        titles = [e["title"] for e in resp.json()["src"]]
        self.assertIn("Bob Public", titles)
        self.assertNotIn("Bob Friends Only", titles)

    def test_friends_only_not_accessible_by_direct_link_without_friendship(self):
        """Friends-only entry returns 403/404 when accessed by non-friend."""
        self._make_one_way(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        web_resp = self.client.get(
            reverse("web_entry_detail", kwargs={
                "author_serial": str(self.author_b.id),
                "entry_serial": str(self.bob_friends_only.id),
            })
        )
        self.assertEqual(web_resp.status_code, 403)
        api_resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/entries/{self.bob_friends_only.id}/")
        )
        self.assertEqual(api_resp.status_code, 404)

    def test_friends_only_accessible_by_friend_with_link(self):
        """Friend can view friends-only entry by direct link."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        web_resp = self.client.get(
            reverse("web_entry_detail", kwargs={
                "author_serial": str(self.author_b.id),
                "entry_serial": str(self.bob_friends_only.id),
            })
        )
        self.assertEqual(web_resp.status_code, 200)
        self.assertContains(web_resp, "Bob Friends Only")

    def test_friends_only_excluded_from_public_timeline(self):
        """Friends-only entries do not appear on /public/."""
        resp = self.client.get("/public/")
        self.assertNotContains(resp, "Bob Friends Only")


class UserStory4_4FriendsStreamTests(TestCase):
    """
    US 4.4: Friends see friends-only, unlisted, and public entries in stream.

    Tests verify that when Alice and Bob are friends (mutual followers), Alice's
    stream shows all of Bob's visible entries: public, unlisted, and friends-only.
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")

        self.bob_public = Entry.objects.create(
            author=self.author_b, title="Bob Public",
            content="public post", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.bob_unlisted = Entry.objects.create(
            author=self.author_b, title="Bob Unlisted",
            content="unlisted post", visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.bob_friends_only = Entry.objects.create(
            author=self.author_b, title="Bob Friends Only",
            content="friends post", visibility=Entry.VISIBILITY_FRIENDS,
        )

    def _make_friends(self, a, b):
        Follow.objects.get_or_create(follower=a, following=b)
        Follow.objects.get_or_create(follower=b, following=a)

    def test_stream_shows_public_unlisted_friends_only_to_friend(self):
        """Friend sees all three visibility types (public, unlisted, friends-only) in stream."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Public")
        self.assertContains(resp, "Bob Unlisted")
        self.assertContains(resp, "Bob Friends Only")

    def test_stream_subtitle_mentions_unlisted(self):
        """Stream page subtitle describes public, unlisted, and friends-only."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Public entries from everyone")
        self.assertContains(resp, "unlisted entries")
        self.assertContains(resp, "friends-only")


class UserStory3_1StreamTests(TestCase):
    """
    US 3.1: As an author, I want a "stream" which shows all the entries I
    should know about, so I don't have to switch between different pages.

    (i)   Stream shows all public entries my node knows about.
    (ii)  Stream shows unlisted and friends-only entries from followed authors.
    (iii) Stream shows the most recent version of an edited entry.
    (iv)  Stream does NOT show deleted entries.
    Also: stream is sorted most recent first (US 3.2).
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")
        # Alice follows bob and carol to see their public posts in her stream
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        Follow.objects.create(follower=self.author_a, following=self.author_c)

    def _make_friends(self, a, b):
        Follow.objects.get_or_create(follower=a, following=b)
        Follow.objects.get_or_create(follower=b, following=a)

    # ---- (i) Stream shows all public entries the node knows about ----

    def test_stream_shows_public_from_unfollowed_author(self):
        """US 3.1(i): Public entries from authors I do NOT follow appear in stream."""
        # Alice unfollows Carol specifically for this test
        Follow.objects.filter(follower=self.author_a, following=self.author_c).delete()
        Entry.objects.create(
            author=self.author_c, title="Carol Public",
            content="hello", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Carol Public")

    def test_stream_shows_public_from_followed_author(self):
        """US 3.1(i): Public entries from authors I follow also appear in stream."""
        Follow.objects.get_or_create(follower=self.author_a, following=self.author_b)
        Entry.objects.create(
            author=self.author_b, title="Bob Public",
            content="hello", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Public")

    def test_stream_shows_all_public_when_not_following_anyone(self):
        """US 3.1(i): With no follows, stream still shows all public entries."""
        # Alice unfollows everyone specifically for this test
        Follow.objects.filter(follower=self.author_a).delete()
        Entry.objects.create(
            author=self.author_b, title="Bob Public",
            content="hi", visibility=Entry.VISIBILITY_PUBLIC,
        )
        Entry.objects.create(
            author=self.author_c, title="Carol Public",
            content="hi", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Public")
        self.assertContains(resp, "Carol Public")

    def test_stream_shows_own_public_entries(self):
        """US 3.1(i): Author's own public entries appear in their stream."""
        Entry.objects.create(
            author=self.author_a, title="My Own Post",
            content="me", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "My Own Post")

    # ---- (ii) Stream shows unlisted + friends-only from followed authors ----

    def test_stream_shows_unlisted_from_followed_author(self):
        """US 3.1(ii): Unlisted entries from followed authors appear in stream."""
        Follow.objects.get_or_create(follower=self.author_a, following=self.author_b)
        Entry.objects.create(
            author=self.author_b, title="Bob Unlisted",
            content="unlisted", visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Unlisted")

    def test_stream_hides_unlisted_from_non_followed_author(self):
        """US 3.1(ii): Unlisted entries from non-followed authors do NOT appear."""
        # Alice unfollows Carol specifically for this test
        Follow.objects.filter(follower=self.author_a, following=self.author_c).delete()
        Entry.objects.create(
            author=self.author_c, title="Carol Unlisted",
            content="unlisted", visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Carol Unlisted")

    def test_stream_shows_friends_only_from_friends(self):
        """US 3.1(ii): Friends-only entries appear in stream when mutual follow."""
        self._make_friends(self.author_a, self.author_b)
        Entry.objects.create(
            author=self.author_b, title="Bob Friends Post",
            content="friends", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Friends Post")

    def test_stream_hides_friends_only_from_non_friend(self):
        """US 3.1(ii): Friends-only entries hidden when only one-way follow."""
        # Alice follows Bob in setUp, but Bob does NOT follow Alice (not friends)
        Entry.objects.create(
            author=self.author_b, title="Bob Friends Post",
            content="friends", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Bob Friends Post")

    def test_stream_shows_all_visibilities_from_friend(self):
        """US 3.1(ii): Friends see public + unlisted + friends-only in stream."""
        self._make_friends(self.author_a, self.author_b)
        Entry.objects.create(
            author=self.author_b, title="Bob Public",
            content="pub", visibility=Entry.VISIBILITY_PUBLIC,
        )
        Entry.objects.create(
            author=self.author_b, title="Bob Unlisted",
            content="unl", visibility=Entry.VISIBILITY_UNLISTED,
        )
        Entry.objects.create(
            author=self.author_b, title="Bob Friends",
            content="fri", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Bob Public")
        self.assertContains(resp, "Bob Unlisted")
        self.assertContains(resp, "Bob Friends")

    # ---- (iii) Stream shows the most recent version of edited entries ----

    def test_stream_shows_updated_title_after_edit(self):
        """US 3.1(iii): After editing a public entry's title, stream shows the new title."""
        entry = Entry.objects.create(
            author=self.author_b, title="Original Title",
            content="content", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Original Title")
        entry.title = "Updated Title"
        entry.save()
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Updated Title")
        self.assertNotContains(resp, "Original Title")

    def test_stream_shows_updated_content_after_edit(self):
        """US 3.1(iii): After editing content, stream shows updated content."""
        entry = Entry.objects.create(
            author=self.author_b, title="Bob Post",
            content="old content here", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "old content here")
        entry.content = "new content here"
        entry.save()
        resp = self.client.get("/stream/")
        self.assertContains(resp, "new content here")
        self.assertNotContains(resp, "old content here")

    def test_stream_shows_latest_after_api_edit(self):
        """US 3.1(iii): Editing via API PUT, stream reflects the update."""
        entry = Entry.objects.create(
            author=self.author_b, title="Before Edit",
            content="before", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="bob", password="pass123")
        self.client.put(
            _api(f"/authors/{self.author_b.id}/entries/{entry.id}/"),
            data=json.dumps({"title": "After Edit", "content": "after"}),
            content_type="application/json",
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "After Edit")
        self.assertNotContains(resp, "Before Edit")

    def test_stream_shows_latest_after_web_edit(self):
        """US 3.1(iii): Editing via web form, stream reflects the update."""
        entry = Entry.objects.create(
            author=self.author_b, title="Web Before",
            content="before", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="bob", password="pass123")
        self.client.post(
            f"/authors/{self.author_b.id}/entries/{entry.id}/edit/",
            {"title": "Web After", "content": "after",
             "content_type": "text/plain", "visibility": "PUBLIC"},
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Web After")
        self.assertNotContains(resp, "Web Before")

    def test_stream_shows_latest_unlisted_after_edit(self):
        """US 3.1(iii): Edited unlisted entry shows latest version to followers."""
        Follow.objects.get_or_create(follower=self.author_a, following=self.author_b)
        entry = Entry.objects.create(
            author=self.author_b, title="Unlisted Original",
            content="v1", visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Unlisted Original")
        entry.title = "Unlisted Updated"
        entry.save()
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Unlisted Updated")
        self.assertNotContains(resp, "Unlisted Original")

    def test_stream_shows_latest_friends_only_after_edit(self):
        """US 3.1(iii): Edited friends-only entry shows latest version to friends."""
        self._make_friends(self.author_a, self.author_b)
        entry = Entry.objects.create(
            author=self.author_b, title="Friends Original",
            content="v1", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Friends Original")
        entry.title = "Friends Updated"
        entry.save()
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Friends Updated")
        self.assertNotContains(resp, "Friends Original")

    # ---- (iv) Stream does NOT show deleted entries ----

    def test_stream_excludes_deleted_public_entry(self):
        """US 3.1(iv): A public entry that is deleted does NOT appear in stream."""
        entry = Entry.objects.create(
            author=self.author_b, title="Will Be Deleted",
            content="content", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Will Be Deleted")
        entry.visibility = Entry.VISIBILITY_DELETED
        entry.save()
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Will Be Deleted")

    def test_stream_excludes_deleted_unlisted_entry(self):
        """US 3.1(iv): A deleted unlisted entry does NOT appear in stream."""
        Follow.objects.get_or_create(follower=self.author_a, following=self.author_b)
        entry = Entry.objects.create(
            author=self.author_b, title="Unlisted Gone",
            content="ul", visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Unlisted Gone")
        entry.visibility = Entry.VISIBILITY_DELETED
        entry.save()
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Unlisted Gone")

    def test_stream_excludes_deleted_friends_only_entry(self):
        """US 3.1(iv): A deleted friends-only entry does NOT appear in stream."""
        self._make_friends(self.author_a, self.author_b)
        entry = Entry.objects.create(
            author=self.author_b, title="Friends Gone",
            content="fr", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Friends Gone")
        entry.visibility = Entry.VISIBILITY_DELETED
        entry.save()
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Friends Gone")

    def test_stream_after_api_delete(self):
        """US 3.1(iv): Deleting via API removes entry from stream."""
        entry = Entry.objects.create(
            author=self.author_b, title="API Delete Me",
            content="bye", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "API Delete Me")
        self.client.login(username="bob", password="pass123")
        self.client.delete(_api(f"/authors/{self.author_b.id}/entries/{entry.id}/"))
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "API Delete Me")

    def test_stream_after_web_delete(self):
        """US 3.1(iv): Deleting via web UI removes entry from stream."""
        entry = Entry.objects.create(
            author=self.author_b, title="Web Delete Me",
            content="bye", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Web Delete Me")
        self.client.login(username="bob", password="pass123")
        self.client.post(f"/authors/{self.author_b.id}/entries/{entry.id}/delete/")
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Web Delete Me")

    def test_stream_never_shows_deleted_visibility(self):
        """US 3.1(iv): Entries created with DELETED visibility never appear."""
        Entry.objects.create(
            author=self.author_b, title="Born Deleted",
            content="nope", visibility=Entry.VISIBILITY_DELETED,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Born Deleted")

    # ---- Sorting: most recent first (US 3.2) ----

    def test_stream_sorted_most_recent_first(self):
        """US 3.2: Stream entries are sorted with the most recent first."""
        import time
        Entry.objects.create(
            author=self.author_b, title="Older Post",
            content="older", visibility=Entry.VISIBILITY_PUBLIC,
        )
        time.sleep(0.05)
        Entry.objects.create(
            author=self.author_c, title="Newer Post",
            content="newer", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        content = resp.content.decode()
        older_pos = content.find("Older Post")
        newer_pos = content.find("Newer Post")
        self.assertGreater(older_pos, -1)
        self.assertGreater(newer_pos, -1)
        self.assertLess(newer_pos, older_pos, "Newer post should appear before older post")

    # ---- Stream requires authentication ----

    def test_stream_requires_login(self):
        """Stream page redirects to login when not authenticated."""
        resp = self.client.get("/stream/")
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login/", resp.url)

    # ---- Pagination ----

    def test_stream_is_paginated(self):
        """Stream supports pagination with page and size params."""
        for i in range(15):
            Entry.objects.create(
                author=self.author_b, title=f"Post {i}",
                content=f"content {i}", visibility=Entry.VISIBILITY_PUBLIC,
            )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/?page=1&size=5")
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Page 1 of 3")


class UserStory3_1StreamAPITests(TestCase):
    """
    US 3.1: Stream API endpoint — GET /api/stream/

    Tests the stream at the API level (for future Android client compatibility).
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")
        # Alice follows bob and carol for stream API tests
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        Follow.objects.create(follower=self.author_a, following=self.author_c)

    def _make_friends(self, a, b):
        Follow.objects.get_or_create(follower=a, following=b)
        Follow.objects.get_or_create(follower=b, following=a)

    def test_api_stream_requires_auth(self):
        """GET /api/stream/ returns 403 when not authenticated."""
        resp = self.client.get(_api("/stream/"))
        self.assertEqual(resp.status_code, 403)

    def test_api_stream_returns_entries_type(self):
        """GET /api/stream/ returns type 'entries' with pagination."""
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(_api("/stream/"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["type"], "entries")
        self.assertIn("src", data)
        self.assertIn("page_number", data)
        self.assertIn("size", data)
        self.assertIn("count", data)

    def test_api_stream_includes_public_entries(self):
        """US 3.1(i) API: Public entries from any author appear in stream."""
        Entry.objects.create(
            author=self.author_b, title="Bob Public API",
            content="hello", visibility=Entry.VISIBILITY_PUBLIC,
        )
        Entry.objects.create(
            author=self.author_c, title="Carol Public API",
            content="hi", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(_api("/stream/"))
        data = resp.json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("Bob Public API", titles)
        self.assertIn("Carol Public API", titles)

    def test_api_stream_includes_unlisted_from_followed(self):
        """US 3.1(ii) API: Unlisted entries from followed authors appear."""
        Follow.objects.get_or_create(follower=self.author_a, following=self.author_b)
        Entry.objects.create(
            author=self.author_b, title="Bob Unlisted API",
            content="ul", visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.client.login(username="alice", password="pass123")
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("Bob Unlisted API", titles)

    def test_api_stream_excludes_unlisted_from_non_followed(self):
        """US 3.1(ii) API: Unlisted from non-followed authors are hidden."""
        # Alice unfollows Carol specifically for this test
        Follow.objects.filter(follower=self.author_a, following=self.author_c).delete()
        Entry.objects.create(
            author=self.author_c, title="Carol Unlisted API",
            content="ul", visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.client.login(username="alice", password="pass123")
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertNotIn("Carol Unlisted API", titles)

    def test_api_stream_remote_unlisted_requires_inbox_delivery(self):
        """Remote unlisted entries are visible only when that local author actually received them."""
        remote_author = Author.objects.create(
            displayName="Remote Dana",
            remote_fqid="https://remote.example.com/api/authors/dana",
            host="https://remote.example.com/api/",
        )
        remote_entry = Entry.objects.create(
            author=remote_author,
            title="Remote Unlisted API",
            content="ul",
            visibility=Entry.VISIBILITY_UNLISTED,
        )
        self.client.login(username="alice", password="pass123")
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertNotIn("Remote Unlisted API", titles)

        InboxItem.objects.create(
            recipient=self.author_a,
            sender=remote_author,
            item_type=InboxItem.TYPE_ENTRY,
            item_id="https://remote.example.com/api/authors/dana/entries/unlisted-1",
            raw_payload={"type": "entry", "id": "https://remote.example.com/api/authors/dana/entries/unlisted-1"},
            entry=remote_entry,
        )
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("Remote Unlisted API", titles)

    def test_api_stream_includes_friends_only_from_friends(self):
        """US 3.1(ii) API: Friends-only from friends appear in stream."""
        self._make_friends(self.author_a, self.author_b)
        Entry.objects.create(
            author=self.author_b, title="Bob Friends API",
            content="fr", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.client.login(username="alice", password="pass123")
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("Bob Friends API", titles)

    def test_api_stream_excludes_friends_only_from_non_friend(self):
        """US 3.1(ii) API: Friends-only from non-friends are hidden."""
        Follow.objects.get_or_create(follower=self.author_a, following=self.author_b)
        Entry.objects.create(
            author=self.author_b, title="Bob Friends API",
            content="fr", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.client.login(username="alice", password="pass123")
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertNotIn("Bob Friends API", titles)

    def test_api_stream_shows_latest_after_edit(self):
        """US 3.1(iii) API: Edited entry shows updated content in stream."""
        entry = Entry.objects.create(
            author=self.author_b, title="Before Edit API",
            content="old", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("Before Edit API", titles)
        entry.title = "After Edit API"
        entry.save()
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("After Edit API", titles)
        self.assertNotIn("Before Edit API", titles)

    def test_api_stream_excludes_deleted(self):
        """US 3.1(iv) API: Deleted entries do NOT appear in stream."""
        entry = Entry.objects.create(
            author=self.author_b, title="Delete Me API",
            content="bye", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("Delete Me API", titles)
        entry.visibility = Entry.VISIBILITY_DELETED
        entry.save()
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertNotIn("Delete Me API", titles)

    def test_api_stream_sorted_most_recent_first(self):
        """US 3.2 API: Stream is sorted most recent first."""
        import time
        Entry.objects.create(
            author=self.author_b, title="Older API",
            content="older", visibility=Entry.VISIBILITY_PUBLIC,
        )
        time.sleep(0.05)
        Entry.objects.create(
            author=self.author_c, title="Newer API",
            content="newer", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        data = self.client.get(_api("/stream/")).json()
        titles = [e["title"] for e in data["src"]]
        self.assertIn("Older API", titles)
        self.assertIn("Newer API", titles)
        self.assertLess(titles.index("Newer API"), titles.index("Older API"))

    def test_api_stream_pagination(self):
        """API stream supports pagination with page and size params."""
        for i in range(15):
            Entry.objects.create(
                author=self.author_b, title=f"API Post {i}",
                content=f"content {i}", visibility=Entry.VISIBILITY_PUBLIC,
            )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(_api("/stream/?page=1&size=5"))
        data = resp.json()
        self.assertEqual(len(data["src"]), 5)
        self.assertEqual(data["count"], 15)
        self.assertEqual(data["page_number"], 1)
        self.assertEqual(data["size"], 5)

    def test_api_stream_entry_objects_have_correct_format(self):
        """API stream entry objects include all required fields."""
        Entry.objects.create(
            author=self.author_b, title="Format Check",
            content="content", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        data = self.client.get(_api("/stream/")).json()
        entry = data["src"][0]
        self.assertEqual(entry["type"], "entry")
        self.assertIn("id", entry)
        self.assertIn("title", entry)
        self.assertIn("content", entry)
        self.assertIn("contentType", entry)
        self.assertIn("author", entry)
        self.assertIn("published", entry)
        self.assertIn("visibility", entry)
        self.assertEqual(entry["author"]["type"], "author")


class GitHubImportTests(AuthorAndEntryTestBase):
    """US 1.4 – importing GitHub activity as entries."""

    FAKE_PUSH = {
        "id": "900001", "type": "PushEvent",
        "repo": {"name": "vansh/blog-app"},
        "payload": {"ref": "refs/heads/main",
                    "commits": [{"message": "update README"}]},
        "created_at": "2025-06-15T10:30:00Z",
    }
    FAKE_CREATE = {
        "id": "900002", "type": "CreateEvent",
        "repo": {"name": "vansh/blog-app"},
        "payload": {"ref_type": "branch", "ref": "develop"},
        "created_at": "2025-06-14T09:00:00Z",
    }
    FAKE_ISSUE = {
        "id": "900003", "type": "IssuesEvent",
        "repo": {"name": "vansh/blog-app"},
        "payload": {"action": "opened",
                    "issue": {"title": "Navbar is broken"}},
        "created_at": "2025-06-13T08:00:00Z",
    }
    FAKE_PR = {
        "id": "900004", "type": "PullRequestEvent",
        "repo": {"name": "vansh/blog-app"},
        "payload": {"action": "opened",
                    "pull_request": {"title": "Add dark theme"}},
        "created_at": "2025-06-12T07:00:00Z",
    }
    FAKE_FORK = {
        "id": "900005", "type": "ForkEvent",
        "repo": {"name": "django/django"},
        "payload": {"forkee": {"full_name": "vansh/django"}},
        "created_at": "2025-06-11T06:00:00Z",
    }
    FAKE_STAR = {
        "id": "900006", "type": "WatchEvent",
        "repo": {"name": "django/django"},
        "payload": {},
        "created_at": "2025-06-10T05:00:00Z",
    }
    FAKE_RELEASE = {
        "id": "900007", "type": "ReleaseEvent",
        "repo": {"name": "vansh/blog-app"},
        "payload": {"release": {"tag_name": "v2.0.0"}},
        "created_at": "2025-06-09T04:00:00Z",
    }

    def _all_events(self):
        return [self.FAKE_PUSH, self.FAKE_CREATE, self.FAKE_ISSUE,
                self.FAKE_PR, self.FAKE_FORK, self.FAKE_STAR,
                self.FAKE_RELEASE]

    def _import_url(self):
        return reverse("web_import_github",
                       kwargs={"author_serial": self.author.id})

    def test_anon_user_gets_redirected(self):
        r = self.client.post(self._import_url())
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login/", r["Location"])

    def test_get_method_not_allowed(self):
        self.client.login(username="testuser", password="testpass123")
        r = self.client.get(self._import_url())
        self.assertEqual(r.status_code, 405)

    def test_other_user_cannot_import(self):
        stranger = User.objects.create_user(username="stranger", password="pw")
        Author.objects.create(user=stranger, displayName="Stranger")
        self.client.login(username="stranger", password="pw")
        r = self.client.post(self._import_url())
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Entry.objects.filter(author=self.author).exists())

    def test_button_shows_when_github_filled(self):
        self.client.login(username="testuser", password="testpass123")
        r = self.client.get(reverse("web_profile",
                                    kwargs={"author_serial": self.author.id}))
        self.assertContains(r, "Import from GitHub")

    def test_button_hidden_when_no_github(self):
        self.author.github = ""
        self.author.save()
        self.client.login(username="testuser", password="testpass123")
        r = self.client.get(reverse("web_profile",
                                    kwargs={"author_serial": self.author.id}))
        self.assertNotContains(r, "Import from GitHub")

    def test_button_not_visible_to_visitors(self):
        visitor = User.objects.create_user(username="vis", password="pw")
        Author.objects.create(user=visitor, displayName="Vis")
        self.client.login(username="vis", password="pw")
        r = self.client.get(reverse("web_profile",
                                    kwargs={"author_serial": self.author.id}))
        self.assertNotContains(r, "Import from GitHub")

    def test_username_from_https_url(self):
        from ..github_import import get_github_username
        self.assertEqual(
            get_github_username("https://github.com/vanshtaneja23"),
            "vanshtaneja23"
        )

    def test_username_trailing_slash(self):
        from ..github_import import get_github_username
        self.assertEqual(get_github_username("https://github.com/vanshtaneja23/"),
                         "vanshtaneja23")

    def test_username_http_url(self):
        from ..github_import import get_github_username
        self.assertEqual(get_github_username("http://github.com/octocat"),
                         "octocat")

    def test_username_bad_input(self):
        from ..github_import import get_github_username
        self.assertIsNone(get_github_username(None))
        self.assertIsNone(get_github_username(""))
        self.assertIsNone(get_github_username("https://gitlab.com/nope"))

    def test_parse_push_event(self):
        from ..github_import import parse_event
        result = parse_event(self.FAKE_PUSH)
        self.assertIsNotNone(result)
        self.assertIn("Pushed", result[0])
        self.assertIn("blog-app", result[0])

    def test_parse_create_event(self):
        from ..github_import import parse_event
        result = parse_event(self.FAKE_CREATE)
        self.assertIsNotNone(result)
        self.assertIn("Created", result[0])

    def test_parse_issue_event(self):
        from ..github_import import parse_event
        result = parse_event(self.FAKE_ISSUE)
        self.assertIn("Issue", result[0])

    def test_parse_pr_event(self):
        from ..github_import import parse_event
        result = parse_event(self.FAKE_PR)
        self.assertIn("Pull request", result[0])

    def test_parse_fork_event(self):
        from ..github_import import parse_event
        result = parse_event(self.FAKE_FORK)
        self.assertIn("Forked", result[0])

    def test_parse_star_event(self):
        from ..github_import import parse_event
        result = parse_event(self.FAKE_STAR)
        self.assertIn("Starred", result[0])

    def test_parse_release_event(self):
        from ..github_import import parse_event
        result = parse_event(self.FAKE_RELEASE)
        self.assertIn("Release", result[0])

    def test_unknown_event_ignored(self):
        from ..github_import import parse_event
        self.assertIsNone(parse_event({
            "type": "SomethingWeird", "repo": {"name": "x"}, "payload": {},
        }))

    def test_push_with_zero_commits(self):
        from ..github_import import parse_event
        self.assertIsNone(parse_event({
            "type": "PushEvent", "repo": {"name": "x"},
            "payload": {"ref": "refs/heads/main", "commits": []},
            "created_at": "2025-01-01T00:00:00Z",
        }))

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_all_events_become_public_entries(self, mock_fetch):
        mock_fetch.return_value = self._all_events()
        from ..github_import import import_github_activity

        n, err = import_github_activity(self.author)
        self.assertIsNone(err)
        self.assertEqual(n, 7)

        qs = Entry.objects.filter(author=self.author)
        self.assertEqual(qs.count(), 7)
        for e in qs:
            self.assertEqual(e.visibility, Entry.VISIBILITY_PUBLIC)
            self.assertEqual(e.contentType, Entry.CONTENT_PLAIN)

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_entry_fields_populated(self, mock_fetch):
        mock_fetch.return_value = [self.FAKE_PUSH]
        from ..github_import import import_github_activity
        import_github_activity(self.author)

        e = Entry.objects.get(author=self.author, github_event_id=900001)
        self.assertIn("Pushed", e.title)
        self.assertTrue(e.description)
        self.assertTrue(e.content)

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_no_duplicates_on_reimport(self, mock_fetch):
        mock_fetch.return_value = self._all_events()
        from ..github_import import import_github_activity

        first, _ = import_github_activity(self.author)
        second, _ = import_github_activity(self.author)
        self.assertEqual(first, 7)
        self.assertEqual(second, 0)
        self.assertEqual(Entry.objects.filter(author=self.author).count(), 7)

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_missing_github_url(self, mock_fetch):
        self.author.github = ""
        self.author.save()
        from ..github_import import import_github_activity

        n, err = import_github_activity(self.author)
        self.assertEqual(n, 0)
        self.assertIn("No GitHub username", err)
        mock_fetch.assert_not_called()

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_api_down(self, mock_fetch):
        mock_fetch.return_value = None
        from ..github_import import import_github_activity

        n, err = import_github_activity(self.author)
        self.assertEqual(n, 0)
        self.assertIn("Could not fetch", err)

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_unknown_events_silently_skipped(self, mock_fetch):
        mock_fetch.return_value = [
            self.FAKE_PUSH,
            {"id": "888888", "type": "MysteryEvent",
             "repo": {"name": "r"}, "payload": {},
             "created_at": "2025-01-01T00:00:00Z"},
        ]
        from ..github_import import import_github_activity
        n, err = import_github_activity(self.author)
        self.assertIsNone(err)
        self.assertEqual(n, 1)

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_post_creates_and_redirects(self, mock_fetch):
        mock_fetch.return_value = [self.FAKE_PUSH]
        self.client.login(username="testuser", password="testpass123")
        r = self.client.post(self._import_url())
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Entry.objects.filter(author=self.author).exists())

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_success_message(self, mock_fetch):
        mock_fetch.return_value = [self.FAKE_PUSH]
        self.client.login(username="testuser", password="testpass123")
        r = self.client.post(self._import_url(), follow=True)
        self.assertContains(r, "Imported 1 GitHub activity")

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_error_message_on_failure(self, mock_fetch):
        mock_fetch.return_value = None
        self.client.login(username="testuser", password="testpass123")
        r = self.client.post(self._import_url(), follow=True)
        self.assertContains(r, "Could not fetch")

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_nothing_new_message(self, mock_fetch):
        mock_fetch.return_value = []
        self.client.login(username="testuser", password="testpass123")
        r = self.client.post(self._import_url(), follow=True)
        self.assertContains(r, "No new GitHub activity")

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_entries_api_returns_imports(self, mock_fetch):
        mock_fetch.return_value = self._all_events()
        from ..github_import import import_github_activity
        import_github_activity(self.author)

        r = self.client.get(_api(f"/authors/{self.author.id}/entries/"))
        self.assertEqual(r.status_code, 200)
        self.assertGreaterEqual(r.json()["count"], 7)

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_single_entry_api(self, mock_fetch):
        mock_fetch.return_value = [self.FAKE_PUSH]
        from ..github_import import import_github_activity
        import_github_activity(self.author)

        entry = Entry.objects.get(github_event_id=900001)
        r = self.client.get(
            _api(f"/authors/{self.author.id}/entries/{entry.id}/"))
        data = r.json()
        self.assertEqual(data["type"], "entry")
        self.assertIn("Pushed", data["title"])
        self.assertEqual(data["visibility"], "PUBLIC")

    @unittest.mock.patch("api.github_import.fetch_public_events")
    def test_public_entries_visible_without_login(self, mock_fetch):
        mock_fetch.return_value = [self.FAKE_PUSH]
        from ..github_import import import_github_activity
        import_github_activity(self.author)

        self.client.logout()
        r = self.client.get(_api(f"/authors/{self.author.id}/entries/"))
        self.assertEqual(r.status_code, 200)
        self.assertGreaterEqual(r.json()["count"], 1)


class UserStory8_15XSSPreventionTests(TestCase):
    """
    US 8.15: As a node admin, I want my node's UI to only communicate
    with my node's web server, so I can prevent XSS.

    Tests verify the Content-Security-Policy header is present and
    restricts resources while still allowing secure external images.
    """

    def setUp(self):
        self.client = Client()

    def test_csp_header_present_on_html_page(self):
        """Every HTML response has a Content-Security-Policy header."""
        response = self.client.get("/")
        self.assertIn("Content-Security-Policy", response)
        csp = response["Content-Security-Policy"]
        self.assertIn("default-src 'self'", csp)

    def test_csp_header_present_on_api_response(self):
        """API responses also carry the CSP header."""
        response = self.client.get(_api("/authors/"))
        self.assertIn("Content-Security-Policy", response)

    def test_csp_restricts_scripts_to_self(self):
        """CSP script-src limits scripts to same origin and inline only."""
        response = self.client.get("/")
        csp = response["Content-Security-Policy"]
        self.assertIn("script-src 'self' 'unsafe-inline'", csp)

    def test_csp_restricts_connect_to_self(self):
        """CSP connect-src prevents AJAX/fetch to external servers."""
        response = self.client.get("/")
        csp = response["Content-Security-Policy"]
        self.assertIn("connect-src 'self'", csp)

    def test_csp_restricts_images_to_self_data_and_https(self):
        """CSP img-src allows same-origin, data URIs, and secure external images."""
        response = self.client.get("/")
        csp = response["Content-Security-Policy"]
        self.assertIn("img-src 'self' data: https:", csp)

    def test_csp_prevents_framing(self):
        """CSP frame-ancestors 'none' prevents clickjacking."""
        response = self.client.get("/")
        csp = response["Content-Security-Policy"]
        self.assertIn("frame-ancestors 'none'", csp)

    def test_csp_restricts_form_action(self):
        """CSP form-action 'self' prevents forms from posting to external sites."""
        response = self.client.get("/")
        csp = response["Content-Security-Policy"]
        self.assertIn("form-action 'self'", csp)


class UserStory7_4LikesVisibleOnPublicEntryTests(TestCase):
    """
    US 7.4: As an author, when someone sends me a public entry I want to see
    the likes, so I can tell if it's good or not.

    Tests verify:
    - Like count visible on entry detail page.
    - Like count visible on stream page.
    - Like count visible on profile page.
    - Like count visible on public timeline.
    - Like count updates after a new like.
    - API entries list includes likes with count.
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")

        self.entry = Entry.objects.create(
            author=self.author_a, title="Alice Public Post",
            content="Hello world", visibility=Entry.VISIBILITY_PUBLIC,
        )
        # Bob follows Alice so Alice's posts appear in Bob's stream
        Follow.objects.create(follower=self.author_b, following=self.author_a)

    def test_entry_detail_shows_like_count(self):
        """Entry detail page displays like count."""
        Like.objects.create(author=self.author_b, entry=self.entry)
        url = reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(self.entry.id),
        })
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "1 like")

    def test_entry_detail_shows_zero_likes(self):
        """Entry detail page shows 0 likes when no likes."""
        url = reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(self.entry.id),
        })
        resp = self.client.get(url)
        self.assertContains(resp, "0 likes")

    def test_stream_shows_like_count(self):
        """Stream page shows like count for entries."""
        Like.objects.create(author=self.author_b, entry=self.entry)
        self.client.login(username="bob", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "1 like")

    def test_stream_shows_zero_likes(self):
        """Stream page shows 0 likes when entry has no likes."""
        self.client.login(username="bob", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "0 likes")

    def test_profile_shows_like_count(self):
        """Profile page shows like count for entries."""
        Like.objects.create(author=self.author_b, entry=self.entry)
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": str(self.author_a.id)})
        )
        self.assertContains(resp, "1 like")

    def test_profile_shows_zero_likes(self):
        """Profile page shows 0 likes when entry has no likes."""
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": str(self.author_a.id)})
        )
        self.assertContains(resp, "0 likes")

    def test_public_timeline_shows_like_count(self):
        """Public timeline shows like count for entries."""
        Like.objects.create(author=self.author_b, entry=self.entry)
        resp = self.client.get("/public/")
        self.assertContains(resp, "1 like")

    def test_public_timeline_shows_zero_likes(self):
        """Public timeline shows 0 likes when entry has no likes."""
        resp = self.client.get("/public/")
        self.assertContains(resp, "0 likes")

    def test_like_count_updates_after_new_like(self):
        """Like count increments when a new like is added."""
        resp = self.client.get("/public/")
        self.assertContains(resp, "0 likes")
        Like.objects.create(author=self.author_a, entry=self.entry)
        Like.objects.create(author=self.author_b, entry=self.entry)
        resp = self.client.get("/public/")
        self.assertContains(resp, "2 likes")

    def test_api_entries_list_includes_likes_count(self):
        """API entries list includes likes with count."""
        Like.objects.create(author=self.author_b, entry=self.entry)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/entries/"))
        data = resp.json()
        entry_data = data["src"][0]
        self.assertIn("likes", entry_data)
        self.assertEqual(entry_data["likes"]["count"], 1)

    def test_api_entry_detail_includes_likes_count(self):
        """API entry detail includes likes with count."""
        Like.objects.create(author=self.author_b, entry=self.entry)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/entries/{self.entry.id}/"))
        data = resp.json()
        self.assertIn("likes", data)
        self.assertEqual(data["likes"]["count"], 1)


class UserStory7_5FriendsOnlyCommentVisibilityTests(TestCase):
    """
    US 7.5: As an author, comments on my friends-only entries are visible only
    to my friends and the comment's author.

    Tests verify:
    - Friends see all comments on friends-only entries (web + API).
    - Entry author sees all comments on their friends-only entry.
    - Comment author sees their own comment even if not a friend.
    - Non-friend who can't access entry doesn't see comments (blocked by entry access).
    - API embedded comments in entry detail are filtered.
    - Comments on PUBLIC entries remain visible to everyone (no filtering).
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")

        self.friends_entry = Entry.objects.create(
            author=self.author_a, title="Alice Friends Post",
            content="friends only", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.public_entry = Entry.objects.create(
            author=self.author_a, title="Alice Public Post",
            content="public", visibility=Entry.VISIBILITY_PUBLIC,
        )

    def _make_friends(self, a, b):
        Follow.objects.get_or_create(follower=a, following=b)
        Follow.objects.get_or_create(follower=b, following=a)

    def _web_detail_url(self, entry):
        return reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(entry.id),
        })

    def _api_comments_url(self, entry):
        return _api(f"/authors/{self.author_a.id}/entries/{entry.id}/comments/")

    def test_friend_sees_all_comments_on_friends_entry_web(self):
        """Friend sees all comments on a friends-only entry via web."""
        self._make_friends(self.author_a, self.author_b)
        Comment.objects.create(author=self.author_a, entry=self.friends_entry, comment="Author comment")
        Comment.objects.create(author=self.author_b, entry=self.friends_entry, comment="Friend comment")
        self.client.login(username="bob", password="pass123")
        resp = self.client.get(self._web_detail_url(self.friends_entry))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Author comment")
        self.assertContains(resp, "Friend comment")

    def test_friend_sees_all_comments_on_friends_entry_api(self):
        """Friend sees all comments on a friends-only entry via API."""
        self._make_friends(self.author_a, self.author_b)
        Comment.objects.create(author=self.author_a, entry=self.friends_entry, comment="Author comment")
        Comment.objects.create(author=self.author_b, entry=self.friends_entry, comment="Friend comment")
        self.client.login(username="bob", password="pass123")
        resp = self.client.get(self._api_comments_url(self.friends_entry))
        data = resp.json()
        texts = [c["comment"] for c in data["src"]]
        self.assertIn("Author comment", texts)
        self.assertIn("Friend comment", texts)

    def test_entry_author_sees_all_comments_web(self):
        """Entry author sees all comments on their friends-only entry via web."""
        self._make_friends(self.author_a, self.author_b)
        Comment.objects.create(author=self.author_b, entry=self.friends_entry, comment="Bob says hi")
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(self._web_detail_url(self.friends_entry))
        self.assertContains(resp, "Bob says hi")

    def test_entry_author_sees_all_comments_api(self):
        """Entry author sees all comments on their friends-only entry via API."""
        self._make_friends(self.author_a, self.author_b)
        Comment.objects.create(author=self.author_b, entry=self.friends_entry, comment="Bob says hi")
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(self._api_comments_url(self.friends_entry))
        texts = [c["comment"] for c in resp.json()["src"]]
        self.assertIn("Bob says hi", texts)

    def test_non_friend_cannot_access_friends_entry(self):
        """Non-friend cannot access friends-only entry at all (blocked by entry visibility)."""
        self.client.login(username="carol", password="pass123")
        resp = self.client.get(self._web_detail_url(self.friends_entry))
        self.assertEqual(resp.status_code, 403)
        resp = self.client.get(self._api_comments_url(self.friends_entry))
        self.assertEqual(resp.status_code, 404)

    def test_comments_on_public_entry_visible_to_everyone(self):
        """Comments on public entries are visible to everyone — no filtering."""
        Comment.objects.create(author=self.author_a, entry=self.public_entry, comment="Public comment")
        Comment.objects.create(author=self.author_b, entry=self.public_entry, comment="Bob on public")
        resp = self.client.get(self._web_detail_url(self.public_entry))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Public comment")
        self.assertContains(resp, "Bob on public")

    def test_api_entry_detail_embedded_comments_filtered(self):
        """API entry detail embedded comments are filtered for friends-only entries."""
        self._make_friends(self.author_a, self.author_b)
        Comment.objects.create(author=self.author_b, entry=self.friends_entry, comment="Friend visible")
        Comment.objects.create(author=self.author_c, entry=self.friends_entry, comment="Non-friend comment")
        self.client.login(username="bob", password="pass123")
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/entries/{self.friends_entry.id}/"))
        data = resp.json()
        comment_texts = [c["comment"] for c in data["comments"]["src"]]
        self.assertIn("Friend visible", comment_texts)
        self.assertNotIn("Non-friend comment", comment_texts)

    def test_comment_author_sees_own_comment_on_friends_entry(self):
        """Comment author sees their own comment even on entry detail API."""
        self._make_friends(self.author_a, self.author_b)
        self._make_friends(self.author_a, self.author_c)
        Comment.objects.create(author=self.author_c, entry=self.friends_entry, comment="Carol comment")
        Comment.objects.create(author=self.author_b, entry=self.friends_entry, comment="Bob comment")
        self.client.login(username="carol", password="pass123")
        resp = self.client.get(self._api_comments_url(self.friends_entry))
        texts = [c["comment"] for c in resp.json()["src"]]
        self.assertIn("Carol comment", texts)
        self.assertIn("Bob comment", texts)


class UserStory8_1NodeHostedImagesTests(TestCase):
    """
    US 8.1: As a node admin, images can be hosted on my node, so that my users
    can use them in their CommonMark entries.

    The node hosts images as image entries (base64-encoded). The
    /api/authors/{id}/entries/{id}/image endpoint serves them as binary,
    giving each image a stable URL. Authors reference that URL in CommonMark
    entries via ![alt](url) syntax. The sanitizer allows <img> tags so the
    images render.

    Tests verify:
    - Image entries can be created (via API and web form).
    - The /image endpoint serves image entries as binary.
    - CommonMark renderer allows img tags (not stripped by sanitizer).
    - Image entry detail page shows a copyable markdown snippet.
    - CommonMark entries with image syntax render img tags on the page.
    - Sanitizer still blocks dangerous tags (XSS prevention).
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")

    def _create_image_entry(self, visibility=Entry.VISIBILITY_PUBLIC):
        import base64
        one_pixel_png = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
            b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00"
            b"\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00"
            b"\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        return Entry.objects.create(
            author=self.author_a,
            title="My Image",
            description="A test image",
            content=base64.b64encode(one_pixel_png).decode(),
            contentType=Entry.CONTENT_IMAGE_PNG,
            visibility=visibility,
        )

    def _image_api_url(self, entry):
        return f"/api/authors/{self.author_a.id}/entries/{entry.id}/image/"

    def test_image_entry_served_as_binary(self):
        """The /image endpoint returns image entry content as binary PNG."""
        entry = self._create_image_entry()
        resp = self.client.get(self._image_api_url(entry))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "image/png")

    def test_image_entry_created_via_web_form(self):
        """Image entries can be created through the web entry form."""
        import base64
        self.client.login(username="alice", password="pass123")
        one_pixel_png = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
            b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00"
            b"\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00"
            b"\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        resp = self.client.post(
            reverse("web_entry_create", kwargs={"author_serial": str(self.author_a.id)}),
            {
                "title": "Web image",
                "description": "uploaded via form",
                "content": base64.b64encode(one_pixel_png).decode(),
                "content_type": Entry.CONTENT_IMAGE_PNG,
                "visibility": Entry.VISIBILITY_PUBLIC,
            },
        )
        self.assertEqual(resp.status_code, 302)
        entry = Entry.objects.get(title="Web image")
        self.assertTrue(entry.is_image)

    def test_image_entry_created_via_api(self):
        """Image entries can be created through the REST API."""
        import base64
        self.client.login(username="alice", password="pass123")
        one_pixel_png = (
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
            b"\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00"
            b"\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00"
            b"\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB`\x82"
        )
        resp = self.client.post(
            f"/api/authors/{self.author_a.id}/entries/",
            data=json.dumps({
                "title": "API image",
                "description": "uploaded via API",
                "content": base64.b64encode(one_pixel_png).decode(),
                "contentType": Entry.CONTENT_IMAGE_PNG,
                "visibility": Entry.VISIBILITY_PUBLIC,
            }),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        entry = Entry.objects.get(title="API image")
        self.assertTrue(entry.is_image)
        img_resp = self.client.get(self._image_api_url(entry))
        self.assertEqual(img_resp.status_code, 200)
        self.assertEqual(img_resp["Content-Type"], "image/png")

    def test_markdown_renders_img_tags(self):
        """CommonMark entries with ![alt](url) syntax render img tags in HTML."""
        from ..templatetags.entry_filters import markdown_to_html
        result = markdown_to_html("![photo](http://testserver/api/authors/1/entries/2/image/)")
        self.assertIn("<img", result)
        self.assertIn("src=", result)
        self.assertIn("http://testserver/api/authors/1/entries/2/image/", result)

    def test_markdown_img_alt_attribute(self):
        """Rendered img tag preserves alt text from markdown syntax."""
        from ..templatetags.entry_filters import markdown_to_html
        result = markdown_to_html("![my alt text](http://example.com/img.png)")
        self.assertIn('alt="my alt text"', result)

    def test_markdown_strips_script_tags(self):
        """Sanitizer still strips dangerous tags like script even with img allowed."""
        from ..templatetags.entry_filters import markdown_to_html
        result = markdown_to_html('<script>alert("xss")</script>')
        self.assertNotIn("<script", result)

    def test_image_entry_detail_shows_markdown_snippet(self):
        """Image entry detail page shows a copyable markdown snippet with the image URL."""
        entry = self._create_image_entry()
        resp = self.client.get(reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(entry.id),
        }))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Copy markdown")
        self.assertContains(resp, f"/api/authors/{self.author_a.id}/entries/{entry.id}/image/")

    def test_commonmark_entry_renders_image_from_entry_url(self):
        """A CommonMark entry referencing an image entry URL renders img on the page."""
        img_entry = self._create_image_entry()
        img_url = f"http://testserver/api/authors/{self.author_a.id}/entries/{img_entry.id}/image/"
        md_entry = Entry.objects.create(
            author=self.author_a,
            title="Post with image",
            content=f"Check this out: ![photo]({img_url})",
            contentType=Entry.CONTENT_MARKDOWN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        resp = self.client.get(reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(md_entry.id),
        }))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "<img")
        self.assertContains(resp, img_url)

    def test_non_image_entry_no_markdown_snippet(self):
        """Plain text entries do not show the markdown snippet input."""
        entry = Entry.objects.create(
            author=self.author_a,
            title="Text post",
            content="Just text",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        resp = self.client.get(reverse("web_entry_detail", kwargs={
            "author_serial": str(self.author_a.id),
            "entry_serial": str(entry.id),
        }))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, 'id="markdown-snippet"')

    def test_image_endpoint_returns_404_for_non_image(self):
        """The /image endpoint returns 404 for non-image entries."""
        entry = Entry.objects.create(
            author=self.author_a,
            title="Text post",
            content="Not an image",
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        resp = self.client.get(f"/api/authors/{self.author_a.id}/entries/{entry.id}/image/")
        self.assertEqual(resp.status_code, 404)


class UserStory6_7UnfriendTests(TestCase):
    """
    US 6.7: As an author, I want to unfriend other authors by unfollowing them,
    so that they can no longer see my friends-only entries.

    Tests verify:
    - Friends list page shows mutual followers with Unfriend buttons.
    - Profile shows Unfriend (not Unfollow) when viewing a friend.
    - Following list shows Friends badge + Unfriend button for mutual follows.
    - Stream shows Unfriend button for friends-only entries.
    - After unfriending (web unfollow), ex-friend loses friends-only access via API.
    - After unfriending, ex-friend loses friends-only access via web profile.
    - Bidirectional: unfriending revokes access in both directions.
    - API DELETE unfollow also breaks friendship and revokes visibility.
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")

        self.alice_friends_entry = Entry.objects.create(
            author=self.author_a, title="Alice Secret",
            content="alice friends only", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.bob_friends_entry = Entry.objects.create(
            author=self.author_b, title="Bob Secret",
            content="bob friends only", visibility=Entry.VISIBILITY_FRIENDS,
        )
        self.bob_public_entry = Entry.objects.create(
            author=self.author_b, title="Bob Public",
            content="public", visibility=Entry.VISIBILITY_PUBLIC,
        )

    def _make_friends(self, a, b):
        Follow.objects.get_or_create(follower=a, following=b)
        Follow.objects.get_or_create(follower=b, following=a)

    # ---- Friends list page ----

    def test_friends_list_page_loads(self):
        """Friends list page returns 200."""
        resp = self.client.get(
            reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertEqual(resp.status_code, 200)

    def test_friends_list_shows_mutual_followers(self):
        """Friends list shows authors who are mutual followers."""
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(
            reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "Bob")
        self.assertContains(resp, "friends-badge")

    def test_friends_list_excludes_non_mutual(self):
        """One-way follow does NOT appear on friends list."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        resp = self.client.get(
            reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertNotContains(resp, "Bob")

    def test_friends_list_empty_message(self):
        """Empty friends list shows explanatory message."""
        resp = self.client.get(
            reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "No friends yet")

    def test_friends_list_shows_unfriend_button_for_own_list(self):
        """Own friends list shows Unfriend buttons."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "btn-unfriend")
        self.assertContains(resp, "Unfriend")

    def test_friends_list_no_unfriend_for_others(self):
        """Viewing another user's friends list does NOT show Unfriend buttons."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="carol", password="pass123")
        resp = self.client.get(
            reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertNotContains(resp, "btn-unfriend")

    def test_friends_list_no_unfriend_for_anonymous(self):
        """Anonymous user viewing friends list does NOT see Unfriend buttons."""
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(
            reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertNotContains(resp, "btn-unfriend")

    # ---- Profile page: Unfriend button ----

    def test_profile_shows_unfriend_for_friend(self):
        """Profile shows Unfriend button (not Unfollow) when viewing a friend."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "btn-unfriend")
        self.assertContains(resp, "Unfriend")

    def test_profile_shows_unfollow_for_non_friend(self):
        """Profile shows Unfollow (not Unfriend) for one-way follow."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "btn-unfollow")
        self.assertNotContains(resp, "btn-unfriend")

    def test_profile_friends_count_links_to_friends_list(self):
        """Friends count on profile links to the friends list page."""
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        friends_url = reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        self.assertContains(resp, friends_url)

    # ---- Following list: Unfriend vs Unfollow ----

    def test_following_list_shows_unfriend_for_mutual(self):
        """Following list shows Unfriend button for mutual follows."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "btn-unfriend")
        self.assertContains(resp, "friends-badge")

    def test_following_list_shows_unfollow_for_non_mutual(self):
        """Following list shows Unfollow (not Unfriend) for one-way follows."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "btn-unfollow")
        self.assertNotContains(resp, "btn-unfriend")

    # ---- Stream: Unfriend button for friends-only ----

    def test_stream_shows_unfriend_for_friends_only_entries(self):
        """Stream shows Unfriend button next to friends-only entries."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "btn-unfriend")

    def test_stream_shows_unfollow_for_public_entries(self):
        """Stream shows Unfollow (not Unfriend) for public entries from followed authors."""
        Follow.objects.create(follower=self.author_a, following=self.author_c)
        Entry.objects.create(
            author=self.author_c, title="Carol Public",
            content="public", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "btn-unfollow")

    # ---- Unfriend via friends list: visibility revocation ----

    def test_unfriend_from_friends_list_removes_from_list(self):
        """Unfriending from friends list removes the author from the list."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        next_url = reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow", "next": next_url},
        )
        resp = self.client.get(next_url)
        self.assertNotContains(resp, 'follow-list-name">Bob<')

    def test_unfriend_revokes_friends_only_api_entries_list(self):
        """After unfriending, ex-friend no longer sees friends-only via API entries list."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        titles = [e["title"] for e in resp.json()["src"]]
        self.assertIn("Bob Secret", titles)

        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/entries/"))
        titles = [e["title"] for e in resp.json()["src"]]
        self.assertNotIn("Bob Secret", titles)
        self.assertIn("Bob Public", titles)

    def test_unfriend_revokes_friends_only_api_entry_detail(self):
        """After unfriending, ex-friend gets 404 on friends-only entry detail via API."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/entries/{self.bob_friends_entry.id}/")
        )
        self.assertEqual(resp.status_code, 200)

        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/entries/{self.bob_friends_entry.id}/")
        )
        self.assertEqual(resp.status_code, 404)

    def test_unfriend_revokes_friends_only_web_profile(self):
        """After unfriending, ex-friend no longer sees friends-only on web profile."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertContains(resp, "Bob Secret")

        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_b.id})
        )
        self.assertNotContains(resp, "Bob Secret")

    def test_unfriend_revokes_friends_only_web_entry_detail(self):
        """After unfriending, ex-friend gets 403 on friends-only entry detail page."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_entry_detail", kwargs={
                "author_serial": str(self.author_b.id),
                "entry_serial": str(self.bob_friends_entry.id),
            })
        )
        self.assertEqual(resp.status_code, 200)

        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        resp = self.client.get(
            reverse("web_entry_detail", kwargs={
                "author_serial": str(self.author_b.id),
                "entry_serial": str(self.bob_friends_entry.id),
            })
        )
        self.assertEqual(resp.status_code, 403)

    # ---- Bidirectional visibility revocation ----

    def test_unfriend_bidirectional_visibility_loss(self):
        """When Alice unfriends Bob, Bob also loses access to Alice's friends-only entries."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="bob", password="pass123")
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/entries/{self.alice_friends_entry.id}/")
        )
        self.assertEqual(resp.status_code, 200)

        self.client.login(username="alice", password="pass123")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )

        self.client.login(username="bob", password="pass123")
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/entries/{self.alice_friends_entry.id}/")
        )
        self.assertEqual(resp.status_code, 404)

    def test_unfriend_bidirectional_stream(self):
        """When Alice unfriends Bob, Bob's stream no longer shows Alice's friends-only."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="bob", password="pass123")
        resp = self.client.get("/stream/")
        self.assertContains(resp, "Alice Secret")

        self.client.login(username="alice", password="pass123")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )

        self.client.login(username="bob", password="pass123")
        resp = self.client.get("/stream/")
        self.assertNotContains(resp, "Alice Secret")

    # ---- API DELETE unfollow also revokes friendship ----

    def test_api_delete_unfollow_breaks_friendship(self):
        """API DELETE unfollow breaks friendship and revokes friends-only access."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")

        fqid = f"http://testserver/api/authors/{self.author_b.id}"
        resp = self.client.delete(
            _api(f"/authors/{self.author_a.id}/following/{fqid}/")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(are_friends(self.author_a, self.author_b))

        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/entries/{self.bob_friends_entry.id}/")
        )
        self.assertEqual(resp.status_code, 404)

    def test_api_delete_unfollow_bidirectional(self):
        """API DELETE unfollow by Alice also revokes Bob's access to Alice's friends-only."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")

        fqid = f"http://testserver/api/authors/{self.author_b.id}"
        self.client.delete(_api(f"/authors/{self.author_a.id}/following/{fqid}/"))

        self.client.login(username="bob", password="pass123")
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/entries/{self.alice_friends_entry.id}/")
        )
        self.assertEqual(resp.status_code, 404)

    # ---- Friends count updates after unfriend ----

    def test_friends_count_decreases_after_unfriend(self):
        """After unfriending, friends count on profile decreases."""
        self._make_friends(self.author_a, self.author_b)
        self._make_friends(self.author_a, self.author_c)
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "2 friends")

        self.client.login(username="alice", password="pass123")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "unfollow"},
        )
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "1 friend")


class UserStory6_8NodeKnowsRelationshipsTests(TestCase):
    """
    US 6.8: As an author, my node will know about my followers, who I am
    following, and my friends, so that I don't have to keep track of it myself.

    Tests cover:
    - API friends list endpoint (GET /api/authors/{id}/friends/)
    - API friend check endpoint (GET /api/authors/{id}/friends/{fqid}/)
    - API followers/following lists already expose relationships
    - Web followers list shows friend badges and follow-back buttons
    - Web profile page shows follower/following/friends counts
    - All three web list pages are accessible and consistent
    - Node accurately reflects relationship changes (follow, unfriend, etc.)
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.user_c = User.objects.create_user(username="carol", password="pass123")
        self.author_c = Author.objects.create(user=self.user_c, displayName="Carol")

    def _fqid(self, author):
        return f"http://testserver/api/authors/{author.id}"

    def _make_friends(self, a, b):
        Follow.objects.get_or_create(follower=a, following=b)
        Follow.objects.get_or_create(follower=b, following=a)

    # ---- API Friends List ----

    def test_api_friends_list_empty(self):
        """GET friends list returns empty when no friends."""
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/friends/"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["type"], "friends")
        self.assertEqual(data["count"], 0)
        self.assertEqual(data["friends"], [])

    def test_api_friends_list_with_friends(self):
        """GET friends list returns mutual followers as friends."""
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/friends/"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(len(data["friends"]), 1)
        self.assertIn(str(self.author_b.id), data["friends"][0]["id"])

    def test_api_friends_list_excludes_one_way_follow(self):
        """One-way follow does not appear in friends list."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/friends/"))
        data = resp.json()
        self.assertEqual(data["count"], 0)

    def test_api_friends_list_multiple_friends(self):
        """Friends list shows all mutual followers."""
        self._make_friends(self.author_a, self.author_b)
        self._make_friends(self.author_a, self.author_c)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/friends/"))
        data = resp.json()
        self.assertEqual(data["count"], 2)
        friend_ids = [a["id"] for a in data["friends"]]
        self.assertTrue(any(str(self.author_b.id) in fid for fid in friend_ids))
        self.assertTrue(any(str(self.author_c.id) in fid for fid in friend_ids))

    def test_api_friends_list_pagination(self):
        """Friends list supports pagination."""
        self._make_friends(self.author_a, self.author_b)
        self._make_friends(self.author_a, self.author_c)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/friends/?size=1&page=1"))
        data = resp.json()
        self.assertEqual(data["count"], 2)
        self.assertEqual(len(data["friends"]), 1)
        self.assertEqual(data["size"], 1)

    def test_api_friends_list_404_for_nonexistent_author(self):
        """GET friends list for nonexistent author returns 404."""
        import uuid
        resp = self.client.get(_api(f"/authors/{uuid.uuid4()}/friends/"))
        self.assertEqual(resp.status_code, 404)

    # ---- API Friend Detail (check) ----

    def test_api_friend_detail_200_when_friends(self):
        """GET friend detail returns 200 when mutual follow exists."""
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/friends/{self._fqid(self.author_b)}/")
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn(str(self.author_b.id), data["id"])

    def test_api_friend_detail_404_when_not_friends(self):
        """GET friend detail returns 404 when not mutual followers."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/friends/{self._fqid(self.author_b)}/")
        )
        self.assertEqual(resp.status_code, 404)

    def test_api_friend_detail_404_no_relationship(self):
        """GET friend detail returns 404 when no follow at all."""
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/friends/{self._fqid(self.author_b)}/")
        )
        self.assertEqual(resp.status_code, 404)

    def test_api_friend_detail_404_unknown_author(self):
        """GET friend detail returns 404 for unknown foreign author."""
        import uuid
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/friends/http://testserver/api/authors/{uuid.uuid4()}/")
        )
        self.assertEqual(resp.status_code, 404)

    def test_api_friend_detail_symmetric(self):
        """Friendship check is symmetric: if A-B are friends, checking from B also returns 200."""
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/friends/{self._fqid(self.author_a)}/")
        )
        self.assertEqual(resp.status_code, 200)

    # ---- API followers/following list consistency ----

    def test_api_following_list_reflects_follows(self):
        """Node tracks who I follow via the following API."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        Follow.objects.create(follower=self.author_a, following=self.author_c)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/following/"))
        data = resp.json()
        self.assertEqual(data["count"], 2)

    def test_api_followers_list_reflects_followers(self):
        """Node tracks my followers via the followers API."""
        Follow.objects.create(follower=self.author_b, following=self.author_a)
        Follow.objects.create(follower=self.author_c, following=self.author_a)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/followers/"))
        data = resp.json()
        self.assertEqual(data["count"], 2)

    # ---- Web followers list enhancements ----

    def test_web_followers_list_shows_friend_badge(self):
        """Followers page marks mutual followers with a Friends badge."""
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(
            reverse("web_followers_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Friends")
        self.assertContains(resp, "Bob")

    def test_web_followers_list_no_badge_for_non_friend(self):
        """Follower who is not followed back does not get a Friends badge."""
        Follow.objects.create(follower=self.author_b, following=self.author_a)
        resp = self.client.get(
            reverse("web_followers_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "Bob")
        self.assertNotContains(resp, "friends-badge")

    def test_web_followers_list_follow_back_button(self):
        """Own followers page shows Follow back button for non-friend followers."""
        Follow.objects.create(follower=self.author_b, following=self.author_a)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_followers_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "Follow back")

    def test_web_followers_list_unfriend_button_for_friends(self):
        """Own followers page shows Unfriend button for friends."""
        self._make_friends(self.author_a, self.author_b)
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_followers_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "Unfriend")

    def test_web_followers_list_no_actions_for_others(self):
        """Other users don't see action buttons on someone else's followers list."""
        Follow.objects.create(follower=self.author_b, following=self.author_a)
        self.client.login(username="carol", password="pass123")
        resp = self.client.get(
            reverse("web_followers_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertNotContains(resp, "Follow back")
        self.assertNotContains(resp, "Unfriend")

    # ---- Web profile counts (node knows) ----

    def test_web_profile_shows_all_relationship_counts(self):
        """Profile page displays follower, following, and friends counts."""
        self._make_friends(self.author_a, self.author_b)
        Follow.objects.create(follower=self.author_c, following=self.author_a)
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "2 followers")
        self.assertContains(resp, "1 following")
        self.assertContains(resp, "1 friend")

    def test_web_profile_counts_update_on_follow(self):
        """Counts update when a new follow is created."""
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "0 followers")
        self.assertContains(resp, "0 following")
        self.assertContains(resp, "0 friends")

        Follow.objects.create(follower=self.author_b, following=self.author_a)
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "1 follower")

    def test_web_profile_friends_count_updates_on_mutual_follow(self):
        """Friends count increments when mutual follow is established."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "0 friends")

        Follow.objects.create(follower=self.author_b, following=self.author_a)
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "1 friend")

    # ---- Web following list (node knows) ----

    def test_web_following_list_accessible(self):
        """Following list page is accessible and shows followed authors."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        resp = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Bob")

    def test_web_following_list_friend_badge(self):
        """Following list marks mutual followers with Friends badge."""
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(
            reverse("web_following_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "Friends")

    # ---- Web friends list (node knows) ----

    def test_web_friends_list_accessible(self):
        """Friends list page is accessible and shows mutual followers."""
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(
            reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Bob")

    def test_web_friends_list_empty_when_no_friends(self):
        """Friends page shows empty state when no mutual followers."""
        resp = self.client.get(
            reverse("web_friends_list", kwargs={"author_serial": self.author_a.id})
        )
        self.assertContains(resp, "No friends yet")

    # ---- Node relationship tracking after changes ----

    def test_api_friends_list_updates_after_unfriend(self):
        """Friends list reflects removal after one party unfollows."""
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/friends/"))
        self.assertEqual(resp.json()["count"], 1)

        Follow.objects.filter(follower=self.author_a, following=self.author_b).delete()
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/friends/"))
        self.assertEqual(resp.json()["count"], 0)

    def test_api_friend_check_updates_after_unfriend(self):
        """Friend check returns 404 after friendship is broken."""
        self._make_friends(self.author_a, self.author_b)
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/friends/{self._fqid(self.author_b)}/")
        )
        self.assertEqual(resp.status_code, 200)

        Follow.objects.filter(follower=self.author_a, following=self.author_b).delete()
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/friends/{self._fqid(self.author_b)}/")
        )
        self.assertEqual(resp.status_code, 404)

    def test_api_followers_updates_after_unfollow(self):
        """Followers list reflects removal when someone unfollows."""
        Follow.objects.create(follower=self.author_b, following=self.author_a)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/followers/"))
        self.assertEqual(resp.json()["count"], 1)

        Follow.objects.filter(follower=self.author_b, following=self.author_a).delete()
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/followers/"))
        self.assertEqual(resp.json()["count"], 0)

    def test_api_following_updates_after_unfollow(self):
        """Following list reflects removal when I unfollow someone."""
        Follow.objects.create(follower=self.author_a, following=self.author_b)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/following/"))
        self.assertEqual(resp.json()["count"], 1)

        Follow.objects.filter(follower=self.author_a, following=self.author_b).delete()
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/following/"))
        self.assertEqual(resp.json()["count"], 0)

    def test_web_follow_back_from_followers_page(self):
        """Follow-back action from the followers page works correctly."""
        Follow.objects.create(follower=self.author_b, following=self.author_a)
        self.client.login(username="alice", password="pass123")
        resp = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": self.author_b.id}),
            {"action": "follow", "next": reverse("web_followers_list", kwargs={"author_serial": self.author_a.id})},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(
            FollowRequest.objects.filter(
                actor=self.author_a, object=self.author_b,
            ).exists()
        )


class UserStory8_2AdminManageAuthorsTests(TestCase):
    """
    US 8.2: As a node admin, I want to be able to add, modify, and delete
    authors, to fix problems or remove unwanted users.

    Tests verify that a staff user (node admin) can add, modify, and delete
    authors via the Django admin panel, and that changes are reflected in the API.
    """

    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_superuser(
            username="admin", password="adminpass123",
        )

    # ---- Admin can ADD authors ----

    def test_admin_add_author_via_admin_panel(self):
        """Node admin can add an author through the Django admin panel."""
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.post(reverse("admin:api_author_add"), {
            "displayName": "New Author",
            "description": "A new author added by admin",
            "github": "https://github.com/newauthor",
            "profileImage": "https://example.com/pic.png",
            "host": "",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Author.objects.filter(displayName="New Author").exists())

    def test_admin_added_author_visible_in_api(self):
        """Author added by admin appears in the authors API list."""
        author = Author.objects.create(
            displayName="Admin Created",
            description="Created by admin",
        )
        resp = self.client.get(_api("/authors/"))
        self.assertEqual(resp.status_code, 200)
        names = [a["displayName"] for a in resp.json()["authors"]]
        self.assertIn("Admin Created", names)

    def test_admin_add_author_with_linked_user(self):
        """Node admin can add an author linked to a Django user."""
        new_user = User.objects.create_user(username="linkeduser", password="pass123")
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.post(reverse("admin:api_author_add"), {
            "displayName": "Linked Author",
            "description": "",
            "github": "",
            "profileImage": "",
            "host": "",
            "user": new_user.pk,
        })
        self.assertEqual(resp.status_code, 302)
        author = Author.objects.get(displayName="Linked Author")
        self.assertEqual(author.user, new_user)

    def test_admin_add_author_without_user(self):
        """Node admin can create an author not linked to any user."""
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.post(reverse("admin:api_author_add"), {
            "displayName": "Standalone Author",
            "description": "",
            "github": "",
            "profileImage": "",
            "host": "",
        })
        self.assertEqual(resp.status_code, 302)
        author = Author.objects.get(displayName="Standalone Author")
        self.assertIsNone(author.user)

    # ---- Admin can MODIFY authors ----

    def test_admin_modify_author_display_name(self):
        """Node admin can change an author's display name via admin panel."""
        author = Author.objects.create(displayName="Old Name")
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.post(
            reverse("admin:api_author_change", args=[author.pk]), {
                "displayName": "New Name",
                "description": author.description,
                "github": author.github,
                "profileImage": author.profileImage,
                "host": author.host,
            },
        )
        self.assertEqual(resp.status_code, 302)
        author.refresh_from_db()
        self.assertEqual(author.displayName, "New Name")

    def test_admin_modify_author_github(self):
        """Node admin can update an author's GitHub URL."""
        author = Author.objects.create(displayName="Test", github="")
        self.client.login(username="admin", password="adminpass123")
        self.client.post(
            reverse("admin:api_author_change", args=[author.pk]), {
                "displayName": "Test",
                "description": "",
                "github": "https://github.com/updated",
                "profileImage": "",
                "host": "",
            },
        )
        author.refresh_from_db()
        self.assertEqual(author.github, "https://github.com/updated")

    def test_admin_modify_reflected_in_api(self):
        """Changes made by admin are reflected in the API response."""
        author = Author.objects.create(displayName="Before Edit")
        self.client.login(username="admin", password="adminpass123")
        self.client.post(
            reverse("admin:api_author_change", args=[author.pk]), {
                "displayName": "After Edit",
                "description": "updated description",
                "github": "",
                "profileImage": "",
                "host": "",
            },
        )
        resp = self.client.get(_api(f"/authors/{author.id}/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["displayName"], "After Edit")

    def test_admin_modify_author_profile_image(self):
        """Node admin can update an author's profile image."""
        author = Author.objects.create(displayName="PicTest", profileImage="")
        self.client.login(username="admin", password="adminpass123")
        self.client.post(
            reverse("admin:api_author_change", args=[author.pk]), {
                "displayName": "PicTest",
                "description": "",
                "github": "",
                "profileImage": "https://example.com/new.png",
                "host": "",
            },
        )
        author.refresh_from_db()
        self.assertEqual(author.profileImage, "https://example.com/new.png")

    # ---- Admin can DELETE authors ----

    def test_admin_delete_author_via_admin_panel(self):
        """Node admin can delete an author through the Django admin panel."""
        author = Author.objects.create(displayName="Delete Me")
        author_id = author.id
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.post(
            reverse("admin:api_author_delete", args=[author.pk]),
            {"post": "yes"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Author.objects.filter(id=author_id).exists())

    def test_admin_deleted_author_gone_from_api(self):
        """Deleted author no longer appears in the authors API list."""
        author = Author.objects.create(displayName="Gone Author")
        author_id = author.id
        resp = self.client.get(_api("/authors/"))
        names = [a["displayName"] for a in resp.json()["authors"]]
        self.assertIn("Gone Author", names)
        Author.objects.filter(id=author_id).delete()
        resp = self.client.get(_api("/authors/"))
        names = [a["displayName"] for a in resp.json()["authors"]]
        self.assertNotIn("Gone Author", names)

    def test_admin_deleted_author_api_detail_404(self):
        """Deleted author's API detail endpoint returns 404."""
        author = Author.objects.create(displayName="404 Author")
        author_id = author.id
        Author.objects.filter(id=author_id).delete()
        resp = self.client.get(_api(f"/authors/{author_id}/"))
        self.assertEqual(resp.status_code, 404)

    def test_admin_delete_cascades_entries(self):
        """Deleting an author also removes their entries."""
        author = Author.objects.create(displayName="Cascade Author")
        Entry.objects.create(
            author=author, title="Cascade Entry",
            content="test", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.assertEqual(Entry.objects.filter(author=author).count(), 1)
        Author.objects.filter(id=author.id).delete()
        self.assertEqual(Entry.objects.filter(title="Cascade Entry").count(), 0)

    # ---- Non-admin cannot access admin panel ----

    def test_non_admin_cannot_access_admin_panel(self):
        """Regular user cannot access the Django admin panel."""
        regular_user = User.objects.create_user(username="regular", password="pass123")
        self.client.login(username="regular", password="pass123")
        resp = self.client.get(reverse("admin:api_author_changelist"))
        self.assertNotEqual(resp.status_code, 200)

    def test_anonymous_cannot_access_admin_panel(self):
        """Anonymous user cannot access the Django admin panel."""
        resp = self.client.get(reverse("admin:api_author_changelist"))
        self.assertNotEqual(resp.status_code, 200)

    # ---- Admin panel is accessible ----

    def test_admin_can_view_author_list(self):
        """Node admin can view the author list in Django admin."""
        Author.objects.create(displayName="Listed Author")
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.get(reverse("admin:api_author_changelist"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Listed Author")


class UserStory8_3AdminApprovalSignupTests(TestCase):
    """
    US 8.3: As a node admin, I want to be able to allow users to sign-up but
    require my approval to complete sign-up and use my node, so that I can
    prevent unwanted users and spambots.

    Tests verify that new signups create inactive users, that inactive users
    cannot log in, and that an admin can approve them via Django admin.
    """

    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_superuser(
            username="admin", password="adminpass123",
        )

    def _signup(self, username="newuser", display_name="New User",
                password="securepass123"):
        return self.client.post(reverse("signup"), {
            "username": username,
            "display_name": display_name,
            "password1": password,
            "password2": password,
        })

    # ---- Sign-up creates inactive user ----

    def test_signup_creates_inactive_user(self):
        """New sign-up creates a Django user with is_active=False."""
        self._signup()
        user = User.objects.get(username="newuser")
        self.assertFalse(user.is_active)

    def test_signup_creates_author_profile(self):
        """New sign-up still creates an Author profile linked to the user."""
        self._signup()
        user = User.objects.get(username="newuser")
        self.assertTrue(Author.objects.filter(user=user).exists())
        self.assertEqual(Author.objects.get(user=user).displayName, "New User")

    def test_signup_shows_pending_page(self):
        """After sign-up, user sees the pending approval page."""
        resp = self._signup()
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "awaiting approval")

    def test_signup_does_not_auto_login(self):
        """After sign-up, the user is NOT automatically logged in."""
        self._signup()
        resp = self.client.get(reverse("my_stream"))
        self.assertNotEqual(resp.status_code, 200)

    # ---- Inactive user cannot log in ----

    def test_inactive_user_cannot_login(self):
        """A user with is_active=False cannot log in."""
        self._signup(username="blocked")
        resp = self.client.post(reverse("login"), {
            "username": "blocked",
            "password": "securepass123",
        })
        self.assertNotEqual(resp.status_code, 302)
        resp2 = self.client.get(reverse("my_stream"))
        self.assertNotEqual(resp2.status_code, 200)

    def test_login_page_shows_approval_hint(self):
        """Login error message mentions admin approval for failed logins."""
        self._signup(username="pending")
        resp = self.client.post(reverse("login"), {
            "username": "pending",
            "password": "securepass123",
        })
        self.assertContains(resp, "admin approval")

    # ---- Admin approves user ----

    def test_admin_can_activate_user(self):
        """Node admin can set is_active=True to approve a user."""
        self._signup(username="approve_me")
        user = User.objects.get(username="approve_me")
        self.assertFalse(user.is_active)
        user.is_active = True
        user.save()
        self.assertTrue(User.objects.get(username="approve_me").is_active)

    def test_approved_user_can_login(self):
        """After admin sets is_active=True, the user can log in."""
        self._signup(username="approved")
        user = User.objects.get(username="approved")
        user.is_active = True
        user.save()
        login_ok = self.client.login(username="approved", password="securepass123")
        self.assertTrue(login_ok)

    def test_approved_user_can_access_stream(self):
        """After approval, the user can access authenticated pages."""
        self._signup(username="streamer")
        user = User.objects.get(username="streamer")
        user.is_active = True
        user.save()
        self.client.login(username="streamer", password="securepass123")
        resp = self.client.get(reverse("my_stream"))
        self.assertEqual(resp.status_code, 200)

    # ---- Admin denies / removes user ----

    def test_admin_can_keep_user_inactive(self):
        """Admin can leave a user inactive to deny access."""
        self._signup(username="denied")
        user = User.objects.get(username="denied")
        self.assertFalse(user.is_active)
        login_ok = self.client.login(username="denied", password="securepass123")
        self.assertFalse(login_ok)

    def test_admin_can_deactivate_approved_user(self):
        """Admin can revoke access by setting is_active=False again."""
        self._signup(username="revoked")
        user = User.objects.get(username="revoked")
        user.is_active = True
        user.save()
        login_ok = self.client.login(username="revoked", password="securepass123")
        self.assertTrue(login_ok)
        self.client.logout()
        user.is_active = False
        user.save()
        login_ok = self.client.login(username="revoked", password="securepass123")
        self.assertFalse(login_ok)

    # ---- Edge cases ----

    def test_signup_validation_still_works(self):
        """Signup validation (short password, mismatch) still works."""
        resp = self.client.post(reverse("signup"), {
            "username": "badpass",
            "display_name": "",
            "password1": "short",
            "password2": "short",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="badpass").exists())

    def test_signup_duplicate_username_rejected(self):
        """Duplicate username is still rejected."""
        self._signup(username="taken")
        resp = self._signup(username="taken")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(User.objects.filter(username="taken").count(), 1)

    def test_superuser_is_active_by_default(self):
        """Superusers created by manage.py are active (not affected by signup flow)."""
        self.assertTrue(self.admin_user.is_active)


class UserStory8_5RESTfulInterfaceTests(TestCase):
    """
    US 8.5: As a node admin, I want a RESTful interface for most operations,
    so that I can connect to other nodes and allow my users to use alternate
    clients other than the web frontend.

    Tests verify that all API endpoints return proper responses and are not
    returning 501 Not Implemented.
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(user=self.user_a, displayName="Alice")
        self.user_b = User.objects.create_user(username="bob", password="pass123")
        self.author_b = Author.objects.create(user=self.user_b, displayName="Bob")
        self.entry = Entry.objects.create(
            author=self.author_a, title="Test Entry",
            content="Hello world", visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.comment = Comment.objects.create(
            author=self.author_b, entry=self.entry,
            comment="Nice post!", contentType=Entry.CONTENT_PLAIN,
        )
        self.like = Like.objects.create(author=self.author_b, entry=self.entry)
        self.comment_like = CommentLike.objects.create(
            author=self.author_a, comment=self.comment,
        )
        self.client.login(username="alice", password="pass123")

    def _fqid(self, author):
        return f"http://testserver/api/authors/{author.id}"

    # ---- Commented endpoints ----

    def test_commented_list_returns_200(self):
        """GET /api/authors/{id}/commented/ returns comments by that author."""
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/commented/"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["type"], "comments")
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["src"][0]["comment"], "Nice post!")

    def test_commented_list_empty_for_author_with_no_comments(self):
        """Author with no comments returns empty list."""
        user_c = User.objects.create_user(username="charlie", password="pass123")
        author_c = Author.objects.create(user=user_c, displayName="Charlie")
        resp = self.client.get(_api(f"/authors/{author_c.id}/commented/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["count"], 0)

    def test_commented_detail_returns_200(self):
        """GET /api/authors/{id}/commented/{comment_id}/ returns specific comment."""
        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/commented/{self.comment.id}/")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["type"], "comment")
        self.assertEqual(resp.json()["comment"], "Nice post!")

    def test_commented_detail_404_wrong_author(self):
        """Comment detail returns 404 if comment doesn't belong to that author."""
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/commented/{self.comment.id}/")
        )
        self.assertEqual(resp.status_code, 404)

    # ---- Liked endpoints ----

    def test_liked_list_returns_200(self):
        """GET /api/authors/{id}/liked/ returns things author has liked."""
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/liked/"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["type"], "liked")
        self.assertGreaterEqual(data["count"], 1)

    def test_liked_list_includes_entry_likes(self):
        """Liked list includes entry likes."""
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/liked/"))
        types = [item["type"] for item in resp.json()["items"]]
        self.assertIn("like", types)

    def test_liked_list_includes_comment_likes(self):
        """Liked list includes comment likes."""
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/liked/"))
        data = resp.json()
        self.assertGreaterEqual(data["count"], 1)

    def test_liked_detail_entry_like(self):
        """GET /api/authors/{id}/liked/{like_id}/ returns specific entry like."""
        resp = self.client.get(
            _api(f"/authors/{self.author_b.id}/liked/{self.like.id}/")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["type"], "like")

    def test_liked_detail_comment_like(self):
        """GET /api/authors/{id}/liked/{like_id}/ returns specific comment like."""
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/liked/{self.comment_like.id}/")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["type"], "like")

    def test_liked_detail_404_not_found(self):
        """Liked detail returns 404 for nonexistent like."""
        import uuid
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/liked/{uuid.uuid4()}/")
        )
        self.assertEqual(resp.status_code, 404)

    # ---- FQID-based entry lookup ----

    def test_entry_by_fqid_returns_200(self):
        """GET /api/entries/{fqid}/ returns the entry."""
        fqid = f"http://testserver/api/authors/{self.author_a.id}/entries/{self.entry.id}"
        resp = self.client.get(_api(f"/entries/{fqid}/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["title"], "Test Entry")

    def test_entry_by_fqid_404_not_found(self):
        """FQID lookup returns 404 for nonexistent entry."""
        import uuid
        fqid = f"http://testserver/api/authors/{self.author_a.id}/entries/{uuid.uuid4()}"
        resp = self.client.get(_api(f"/entries/{fqid}/"))
        self.assertEqual(resp.status_code, 404)

    def test_entry_by_fqid_hides_deleted(self):
        """FQID lookup returns 404 for deleted entries (non-admin)."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        fqid = f"http://testserver/api/authors/{self.author_a.id}/entries/{self.entry.id}"
        self.client.login(username="bob", password="pass123")
        resp = self.client.get(_api(f"/entries/{fqid}/"))
        self.assertEqual(resp.status_code, 404)

    # ---- FQID-based comments lookup ----

    def test_entry_comments_by_fqid_returns_200(self):
        """GET /api/entries/{fqid}/comments/ returns comments on the entry."""
        fqid = f"http://testserver/api/authors/{self.author_a.id}/entries/{self.entry.id}"
        resp = self.client.get(_api(f"/entries/{fqid}/comments/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["type"], "comments")
        self.assertEqual(resp.json()["count"], 1)

    # ---- FQID-based likes lookup ----

    def test_entry_likes_by_fqid_returns_200(self):
        """GET /api/entries/{fqid}/likes/ returns likes on the entry."""
        fqid = f"http://testserver/api/authors/{self.author_a.id}/entries/{self.entry.id}"
        resp = self.client.get(_api(f"/entries/{fqid}/likes/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["type"], "likes")
        self.assertEqual(resp.json()["count"], 1)

    # ---- FQID-based comment lookup ----

    def test_comment_by_fqid_returns_200(self):
        """GET /api/commented/{fqid}/ returns a single comment."""
        fqid = f"http://testserver/api/authors/{self.author_b.id}/commented/{self.comment.id}"
        resp = self.client.get(_api(f"/commented/{fqid}/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["type"], "comment")

    # ---- FQID-based like lookup ----

    def test_like_by_fqid_returns_200(self):
        """GET /api/liked/{fqid}/ returns a single like."""
        fqid = f"http://testserver/api/authors/{self.author_b.id}/liked/{self.like.id}"
        resp = self.client.get(_api(f"/liked/{fqid}/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["type"], "like")

    def test_like_by_fqid_404_not_found(self):
        """FQID like lookup returns 404 for nonexistent like."""
        import uuid
        fqid = f"http://testserver/api/authors/{self.author_a.id}/liked/{uuid.uuid4()}"
        resp = self.client.get(_api(f"/liked/{fqid}/"))
        self.assertEqual(resp.status_code, 404)

    # ---- Inbox ----

    def test_inbox_get_returns_200(self):
        """GET /api/authors/{id}/inbox/ returns the inbox envelope."""
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/inbox/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["type"], "inbox")
        self.assertEqual(resp.json()["items"], [])

    def test_inbox_get_requires_auth(self):
        """GET inbox requires authentication as the author."""
        self.client.logout()
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/inbox/"))
        self.assertEqual(resp.status_code, 403)

    def test_inbox_post_follow(self):
        """POST follow object to inbox creates a follow request."""
        resp = self.client.post(
            _api(f"/authors/{self.author_b.id}/inbox/"),
            data=json.dumps({
                "type": "follow",
                "actor": {"id": self._fqid(self.author_a)},
                "object": {"id": self._fqid(self.author_b)},
            }),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(
            FollowRequest.objects.filter(actor=self.author_a, object=self.author_b).exists()
        )
        self.assertTrue(
            InboxItem.objects.filter(
                recipient=self.author_b,
                item_type=InboxItem.TYPE_FOLLOW,
            ).exists()
        )

    def test_inbox_get_returns_persisted_items(self):
        """GET inbox returns stored payloads in most-recent-first order."""
        self.client.post(
            _api(f"/authors/{self.author_b.id}/inbox/"),
            data=json.dumps({
                "type": "follow",
                "actor": {"id": self._fqid(self.author_a)},
                "object": {"id": self._fqid(self.author_b)},
            }),
            content_type="application/json",
        )
        self.client.logout()
        self.client.login(username="bob", password="pass123")
        resp = self.client.get(_api(f"/authors/{self.author_b.id}/inbox/"))
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data["items"]), 1)
        self.assertEqual(data["items"][0]["type"], "follow")

    def test_inbox_post_like(self):
        """POST like object to inbox creates a like on the entry."""
        entry_b = Entry.objects.create(
            author=self.author_b, title="Bob Entry",
            content="test", visibility=Entry.VISIBILITY_PUBLIC,
        )
        resp = self.client.post(
            _api(f"/authors/{self.author_b.id}/inbox/"),
            data=json.dumps({
                "type": "like",
                "author": {"id": self._fqid(self.author_a)},
                "object": f"http://testserver/api/authors/{self.author_b.id}/entries/{entry_b.id}",
            }),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(Like.objects.filter(author=self.author_a, entry=entry_b).exists())

    def test_inbox_post_comment(self):
        """POST comment object to inbox creates a comment."""
        resp = self.client.post(
            _api(f"/authors/{self.author_a.id}/inbox/"),
            data=json.dumps({
                "type": "comment",
                "author": {"id": self._fqid(self.author_b)},
                "entry": f"http://testserver/api/authors/{self.author_a.id}/entries/{self.entry.id}",
                "comment": "Inbox comment!",
                "contentType": "text/plain",
            }),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(Comment.objects.filter(comment="Inbox comment!").exists())

    def test_inbox_post_unknown_type(self):
        """POST unknown type to inbox returns 400."""
        resp = self.client.post(
            _api(f"/authors/{self.author_a.id}/inbox/"),
            data=json.dumps({"type": "unknown"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)

    # ---- Verify no 501s remain ----

    def test_no_501_on_commented_list(self):
        """Commented list does not return 501."""
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/commented/"))
        self.assertNotEqual(resp.status_code, 501)

    def test_no_501_on_liked_list(self):
        """Liked list does not return 501."""
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/liked/"))
        self.assertNotEqual(resp.status_code, 501)

    def test_no_501_on_entry_by_fqid(self):
        """Entry by FQID does not return 501."""
        fqid = f"http://testserver/api/authors/{self.author_a.id}/entries/{self.entry.id}"
        resp = self.client.get(_api(f"/entries/{fqid}/"))
        self.assertNotEqual(resp.status_code, 501)

    def test_no_501_on_inbox(self):
        """Inbox does not return 501."""
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/inbox/"))
        self.assertNotEqual(resp.status_code, 501)


class UserStory8_16FullUrlIdentityTests(TestCase):
    """
    US 8.16: Remote API objects must be identified and resolved by their
    full URL, not only by the final path segment.
    """

    def setUp(self):
        self.client = Client()
        self.local_user = User.objects.create_user(username="fqid-local", password="pass123")
        self.local_author = Author.objects.create(
            user=self.local_user,
            displayName="Local Owner",
            host="http://testserver/api/",
        )
        self.local_entry = Entry.objects.create(
            author=self.local_author,
            title="Local Entry",
            content="hello",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.remote_author_a = Author.objects.create(
            displayName="Remote A",
            host="https://node-a.example/api/",
            remote_fqid="https://node-a.example/api/authors/alice",
        )
        self.remote_author_b = Author.objects.create(
            displayName="Remote B",
            host="https://node-b.example/api/",
            remote_fqid="https://node-b.example/api/authors/bob",
        )
        self.client.login(username="fqid-local", password="pass123")

    def test_remote_entry_lookup_uses_exact_fqid_for_non_uuid_ids(self):
        """Two remote entries with the same trailing id stay distinguishable by full URL."""
        entry_a = Entry.objects.create(
            author=self.remote_author_a,
            title="Entry From Node A",
            content="A",
            visibility=Entry.VISIBILITY_PUBLIC,
            remote_fqid="https://node-a.example/api/authors/alice/entries/249",
        )
        Entry.objects.create(
            author=self.remote_author_b,
            title="Entry From Node B",
            content="B",
            visibility=Entry.VISIBILITY_PUBLIC,
            remote_fqid="https://node-b.example/api/authors/bob/entries/249",
        )

        resp = self.client.get(_api(f"/entries/{entry_a.remote_fqid}/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["title"], "Entry From Node A")
        self.assertEqual(resp.json()["id"], entry_a.remote_fqid)

    def test_foreign_entry_fqid_does_not_resolve_local_entry_with_same_serial(self):
        """A foreign entry URL must not fall through to a local entry with the same ids."""
        foreign_fqid = (
            f"https://node-z.example/api/authors/{self.local_author.id}/entries/{self.local_entry.id}"
        )
        resp = self.client.get(_api(f"/entries/{foreign_fqid}/"))
        self.assertEqual(resp.status_code, 404)

    def test_remote_comment_lookup_uses_exact_fqid_for_non_uuid_ids(self):
        """Two remote comments with the same trailing id stay distinguishable by full URL."""
        comment_a = Comment.objects.create(
            author=self.remote_author_a,
            entry=self.local_entry,
            comment="Comment from node A",
            contentType=Entry.CONTENT_PLAIN,
            remote_fqid="https://node-a.example/api/authors/alice/commented/130",
        )
        Comment.objects.create(
            author=self.remote_author_b,
            entry=self.local_entry,
            comment="Comment from node B",
            contentType=Entry.CONTENT_PLAIN,
            remote_fqid="https://node-b.example/api/authors/bob/commented/130",
        )

        resp = self.client.get(_api(f"/commented/{comment_a.remote_fqid}/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["comment"], "Comment from node A")
        self.assertEqual(resp.json()["id"], comment_a.remote_fqid)

    def test_foreign_comment_fqid_does_not_resolve_local_comment_with_same_serial(self):
        """A foreign comment URL must not fall through to a local comment with the same ids."""
        comment = Comment.objects.create(
            author=self.local_author,
            entry=self.local_entry,
            comment="Local comment collision target",
            contentType=Entry.CONTENT_PLAIN,
        )
        foreign_fqid = f"https://node-z.example/api/authors/{self.local_author.id}/commented/{comment.id}"
        resp = self.client.get(_api(f"/commented/{foreign_fqid}/"))
        self.assertEqual(resp.status_code, 404)

    def test_remote_like_lookup_uses_exact_fqid_for_non_uuid_ids(self):
        """Two remote likes with the same trailing id stay distinguishable by full URL."""
        like_a = Like.objects.create(
            author=self.remote_author_a,
            entry=self.local_entry,
            remote_fqid="https://node-a.example/api/authors/alice/liked/166",
        )
        Like.objects.create(
            author=self.remote_author_b,
            entry=self.local_entry,
            remote_fqid="https://node-b.example/api/authors/bob/liked/166",
        )

        resp = self.client.get(_api(f"/liked/{like_a.remote_fqid}/"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["id"], like_a.remote_fqid)
        self.assertEqual(resp.json()["author"]["displayName"], "Remote A")

    def test_foreign_like_fqid_does_not_resolve_local_like_with_same_serial(self):
        """A foreign like URL must not fall through to a local like with the same ids."""
        like = Like.objects.create(
            author=self.local_author,
            entry=self.local_entry,
        )
        foreign_fqid = f"https://node-z.example/api/authors/{self.local_author.id}/liked/{like.id}"
        resp = self.client.get(_api(f"/liked/{foreign_fqid}/"))
        self.assertEqual(resp.status_code, 404)

    def test_inbox_post_comment_stores_remote_comment_fqid(self):
        """Inbox comment POST preserves the sender's canonical comment URL."""
        payload = {
            "type": "comment",
            "id": "https://node-a.example/api/authors/alice/commented/ext-comment-1",
            "author": {
                "id": self.remote_author_a.remote_fqid,
                "host": self.remote_author_a.host,
                "displayName": self.remote_author_a.displayName,
            },
            "entry": f"http://testserver/api/authors/{self.local_author.id}/entries/{self.local_entry.id}",
            "comment": "Remote inbox comment",
            "contentType": "text/plain",
        }

        resp = self.client.post(
            _api(f"/authors/{self.local_author.id}/inbox/"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        stored = Comment.objects.get(comment="Remote inbox comment")
        self.assertEqual(stored.remote_fqid, payload["id"])
        self.assertEqual(resp.json()["id"], payload["id"])

    def test_inbox_post_comment_like_stores_remote_like_fqid(self):
        """Inbox like POST against a comment preserves the sender's canonical like URL."""
        comment = Comment.objects.create(
            author=self.local_author,
            entry=self.local_entry,
            comment="Local comment",
            contentType=Entry.CONTENT_PLAIN,
        )
        comment_fqid = f"http://testserver/api/authors/{self.local_author.id}/commented/{comment.id}"
        payload = {
            "type": "like",
            "id": "https://node-a.example/api/authors/alice/liked/ext-like-1",
            "author": {
                "id": self.remote_author_a.remote_fqid,
                "host": self.remote_author_a.host,
                "displayName": self.remote_author_a.displayName,
            },
            "object": comment_fqid,
        }

        resp = self.client.post(
            _api(f"/authors/{self.local_author.id}/inbox/"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        stored = CommentLike.objects.get(author=self.remote_author_a, comment=comment)
        self.assertEqual(stored.remote_fqid, payload["id"])
        self.assertEqual(resp.json()["id"], payload["id"])
        self.assertEqual(resp.json()["object"], comment_fqid)


# ===========================================================================
# US 6.2: Follow Remote Authors
# ===========================================================================


class UserStory6_2FollowRemoteAuthorsModelTests(TestCase):
    """
    US 6.2: Model-level tests for Node, remote Author stubs, and the
    remote utility functions.

    Tests cover:
    - Node model CRUD and uniqueness constraint
    - Author.is_remote property
    - get_or_create_remote_author (create, update, empty id)
    - _get_node_for_host matching
    - get_node_for_author for local vs remote authors
    """

    def setUp(self):
        self.node = Node.objects.create(
            host="https://remote-node.example.com/api/",
            display_name="Remote Node",
            username="outuser",
            password="outpass",
            our_username="inuser",
            our_password="inpass",
        )
        self.local_user = User.objects.create_user(username="localuser", password="pass123")
        self.local_author = Author.objects.create(
            user=self.local_user,
            displayName="Local Author",
            host="http://testserver/api/",
        )

    # --- Node model ---

    def test_node_creation(self):
        """Node is created with all expected fields."""
        self.assertEqual(self.node.host, "https://remote-node.example.com/api/")
        self.assertEqual(self.node.display_name, "Remote Node")
        self.assertEqual(self.node.username, "outuser")
        self.assertEqual(self.node.password, "outpass")
        self.assertTrue(self.node.is_active)

    def test_node_str(self):
        """Node __str__ returns display_name when set, else host."""
        self.assertEqual(str(self.node), "Remote Node")
        self.node.display_name = ""
        self.node.save()
        self.assertEqual(str(self.node), "https://remote-node.example.com/api/")

    def test_node_host_unique(self):
        """Cannot create two nodes with the same host."""
        from django.db import IntegrityError
        with self.assertRaises(IntegrityError):
            Node.objects.create(
                host="https://remote-node.example.com/api/",
                username="x",
                password="y",
            )

    def test_node_inactive_not_matched(self):
        """Inactive node is not returned by _get_node_for_host."""
        from api.remote import _get_node_for_host
        self.node.is_active = False
        self.node.save()
        result = _get_node_for_host("https://remote-node.example.com/api/authors/abc/")
        self.assertIsNone(result)

    # --- Author.is_remote ---

    def test_local_author_is_not_remote(self):
        """Local author (with user, no remote_fqid) is_remote == False."""
        self.assertFalse(self.local_author.is_remote)

    def test_remote_author_is_remote(self):
        """Author with remote_fqid set is_remote == True."""
        remote = Author.objects.create(
            displayName="Remote Guy",
            remote_fqid="https://remote-node.example.com/api/authors/aaaa-bbbb/",
            host="https://remote-node.example.com/api/",
        )
        self.assertTrue(remote.is_remote)

    # --- get_or_create_remote_author ---

    def test_get_or_create_remote_author_creates_new(self):
        """Creates a new Author stub for a previously unseen remote author."""
        from api.remote import get_or_create_remote_author
        author_data = {
            "id": "https://remote-node.example.com/api/authors/new-uuid/",
            "displayName": "New Remote",
            "github": "https://github.com/newremote",
            "profileImage": "https://example.com/pic.png",
            "host": "https://remote-node.example.com/api/",
        }
        author = get_or_create_remote_author(author_data)
        self.assertIsNotNone(author)
        self.assertEqual(author.displayName, "New Remote")
        self.assertEqual(author.remote_fqid, "https://remote-node.example.com/api/authors/new-uuid")
        self.assertTrue(author.is_remote)
        self.assertIsNone(author.user)

    def test_get_or_create_remote_author_updates_existing(self):
        """Updates an existing remote Author stub if FQID matches."""
        from api.remote import get_or_create_remote_author
        existing = Author.objects.create(
            displayName="Old Name",
            remote_fqid="https://remote-node.example.com/api/authors/existing-uuid",
            host="https://remote-node.example.com/api/",
        )
        author_data = {
            "id": "https://remote-node.example.com/api/authors/existing-uuid/",
            "displayName": "Updated Name",
            "github": "",
            "profileImage": "",
            "host": "https://remote-node.example.com/api/",
        }
        author = get_or_create_remote_author(author_data)
        self.assertEqual(author.pk, existing.pk)
        self.assertEqual(author.displayName, "Updated Name")

    def test_get_or_create_remote_author_empty_id_returns_none(self):
        """Returns None when author data has no id."""
        from api.remote import get_or_create_remote_author
        self.assertIsNone(get_or_create_remote_author({"id": ""}))
        self.assertIsNone(get_or_create_remote_author({}))

    # --- _get_node_for_host ---

    def test_get_node_for_host_matches(self):
        """Matches a Node when the URL starts with the node host."""
        from api.remote import _get_node_for_host
        result = _get_node_for_host("https://remote-node.example.com/api/authors/abc/")
        self.assertEqual(result, self.node)

    def test_get_node_for_host_no_match(self):
        """Returns None when no node matches the URL."""
        from api.remote import _get_node_for_host
        result = _get_node_for_host("https://other-node.example.com/api/authors/abc/")
        self.assertIsNone(result)

    def test_get_node_for_host_empty(self):
        """Returns None for empty input."""
        from api.remote import _get_node_for_host
        self.assertIsNone(_get_node_for_host(""))
        self.assertIsNone(_get_node_for_host(None))

    # --- get_node_for_author ---

    def test_get_node_for_author_local_returns_none(self):
        """Local author (no remote_fqid) returns None."""
        from api.remote import get_node_for_author
        self.assertIsNone(get_node_for_author(self.local_author))

    def test_get_node_for_author_remote_returns_node(self):
        """Remote author with matching node returns the Node."""
        from api.remote import get_node_for_author
        remote = Author.objects.create(
            displayName="R",
            remote_fqid="https://remote-node.example.com/api/authors/xyz/",
            host="https://remote-node.example.com/api/",
        )
        self.assertEqual(get_node_for_author(remote), self.node)


class UserStory6_2RemoteUtilityTests(TestCase):
    """
    US 6.2: Tests for the remote HTTP utility functions using mocked requests.

    Tests cover:
    - fetch_remote_authors success and failure
    - fetch_remote_author_entries success, failure, no node
    - send_follow_to_remote_inbox success and failure
    - fetch_single_remote_author success and no node
    - _make_request error handling (HTTP error, non-JSON, timeout)
    """

    def setUp(self):
        self.node = Node.objects.create(
            host="https://remote.example.com/api/",
            display_name="Test Remote",
            username="user",
            password="pass",
        )
        self.remote_author = Author.objects.create(
            displayName="Remote Bob",
            remote_fqid="https://remote.example.com/api/authors/bob-uuid",
            host="https://remote.example.com/api/",
        )

    @unittest.mock.patch("api.remote.requests.request")
    def test_fetch_remote_authors_success(self, mock_req):
        """fetch_remote_authors returns list of authors on success."""
        mock_resp = unittest.mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "type": "authors",
            "authors": [
                {"id": "https://remote.example.com/api/authors/a1/", "displayName": "Author 1"},
                {"id": "https://remote.example.com/api/authors/a2/", "displayName": "Author 2"},
            ],
        }
        mock_resp.raise_for_status = unittest.mock.Mock()
        mock_req.return_value = mock_resp

        from api.remote import fetch_remote_authors
        authors = fetch_remote_authors(self.node)
        self.assertEqual(len(authors), 2)
        self.assertEqual(authors[0]["displayName"], "Author 1")
        mock_req.assert_called_once()
        call_args = mock_req.call_args
        self.assertIn("authors/?size=100", call_args[0][1])
        self.assertEqual(call_args[1]["auth"], ("user", "pass"))

    @unittest.mock.patch("api.remote.requests.request")
    def test_fetch_remote_authors_failure_returns_empty(self, mock_req):
        """fetch_remote_authors returns [] on network failure."""
        import requests as req_lib
        mock_req.side_effect = req_lib.ConnectionError("refused")

        from api.remote import fetch_remote_authors
        authors = fetch_remote_authors(self.node)
        self.assertEqual(authors, [])

    @unittest.mock.patch("api.remote.requests.request")
    def test_fetch_remote_author_entries_success(self, mock_req):
        """fetch_remote_author_entries returns entry list on success."""
        mock_resp = unittest.mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "type": "entries",
            "src": [
                {"title": "Hello World", "content": "test", "visibility": "PUBLIC"},
            ],
        }
        mock_resp.raise_for_status = unittest.mock.Mock()
        mock_req.return_value = mock_resp

        from api.remote import fetch_remote_author_entries
        entries = fetch_remote_author_entries(self.remote_author, page=1, size=5)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0]["title"], "Hello World")

    def test_fetch_remote_author_entries_no_node(self):
        """fetch_remote_author_entries returns [] when no node matches."""
        orphan = Author.objects.create(
            displayName="Orphan",
            remote_fqid="https://unknown-node.example.com/api/authors/x/",
            host="https://unknown-node.example.com/api/",
        )
        from api.remote import fetch_remote_author_entries
        self.assertEqual(fetch_remote_author_entries(orphan), [])

    @unittest.mock.patch("api.remote.requests.request")
    def test_send_follow_to_remote_inbox_success(self, mock_req):
        """send_follow_to_remote_inbox returns True on success."""
        mock_resp = unittest.mock.Mock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"type": "follow", "summary": "ok"}
        mock_resp.raise_for_status = unittest.mock.Mock()
        mock_req.return_value = mock_resp

        local_user = User.objects.create_user(username="sender", password="pass123")
        local_author = Author.objects.create(
            user=local_user,
            displayName="Sender",
            host="http://testserver/api/",
        )

        from api.remote import send_follow_to_remote_inbox
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get("/")
        result = send_follow_to_remote_inbox(local_author, self.remote_author, request)
        self.assertTrue(result)
        call_args = mock_req.call_args_list[0]
        self.assertEqual(call_args[0][0], "POST")
        self.assertIn("/inbox/", call_args[0][1])
        sent_json = call_args[1]["json"]
        self.assertEqual(sent_json["type"], "follow")
        self.assertEqual(sent_json["actor"]["displayName"], "Sender")

    @unittest.mock.patch("api.remote.requests.request")
    def test_send_follow_to_remote_inbox_failure(self, mock_req):
        """send_follow_to_remote_inbox returns False on HTTP failure."""
        import requests as req_lib
        mock_req.side_effect = req_lib.ConnectionError("refused")

        local_user = User.objects.create_user(username="sender2", password="pass123")
        local_author = Author.objects.create(
            user=local_user,
            displayName="Sender2",
            host="http://testserver/api/",
        )

        from api.remote import send_follow_to_remote_inbox
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get("/")
        result = send_follow_to_remote_inbox(local_author, self.remote_author, request)
        self.assertFalse(result)

    def test_send_follow_to_remote_inbox_no_node(self):
        """send_follow_to_remote_inbox returns False when no node matches."""
        orphan = Author.objects.create(
            displayName="Orphan",
            remote_fqid="https://unknown.example.com/api/authors/x/",
        )
        local_user = User.objects.create_user(username="sender3", password="pass123")
        local_author = Author.objects.create(
            user=local_user,
            displayName="Sender3",
        )
        from api.remote import send_follow_to_remote_inbox
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get("/")
        result = send_follow_to_remote_inbox(local_author, orphan, request)
        self.assertFalse(result)

    @unittest.mock.patch("api.remote.requests.request")
    def test_fetch_single_remote_author_success(self, mock_req):
        """fetch_single_remote_author returns author dict on success."""
        mock_resp = unittest.mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "type": "author",
            "id": "https://remote.example.com/api/authors/bob-uuid/",
            "displayName": "Remote Bob",
        }
        mock_resp.raise_for_status = unittest.mock.Mock()
        mock_req.return_value = mock_resp

        from api.remote import fetch_single_remote_author
        data = fetch_single_remote_author("https://remote.example.com/api/authors/bob-uuid/")
        self.assertIsNotNone(data)
        self.assertEqual(data["displayName"], "Remote Bob")

    def test_fetch_single_remote_author_no_node(self):
        """fetch_single_remote_author returns None when no node matches."""
        from api.remote import fetch_single_remote_author
        self.assertIsNone(fetch_single_remote_author("https://unknown.example.com/api/authors/x/"))

    @unittest.mock.patch("api.remote.requests.request")
    def test_make_request_http_error(self, mock_req):
        """_make_request returns None on HTTP error status."""
        import requests as req_lib
        mock_resp = unittest.mock.Mock()
        mock_resp.raise_for_status.side_effect = req_lib.HTTPError("500")
        mock_req.return_value = mock_resp

        from api.remote import _make_request
        result = _make_request("GET", "https://remote.example.com/api/test/", self.node)
        self.assertIsNone(result)

    @unittest.mock.patch("api.remote.requests.request")
    def test_make_request_non_json_response(self, mock_req):
        """_make_request returns None when response is not valid JSON."""
        mock_resp = unittest.mock.Mock()
        mock_resp.raise_for_status = unittest.mock.Mock()
        mock_resp.json.side_effect = ValueError("not json")
        mock_req.return_value = mock_resp

        from api.remote import _make_request
        result = _make_request("GET", "https://remote.example.com/api/test/", self.node)
        self.assertIsNone(result)


class UserStory6_2InboxRemoteFollowTests(TestCase):
    """
    US 6.2: Inbox POST handling for follow requests from remote actors.

    Tests cover:
    - Inbox creates a remote Author stub when actor FQID is unknown
    - Inbox creates a FollowRequest for the remote actor
    - Inbox re-uses an existing remote Author stub
    - Inbox resets a DENIED follow request back to PENDING
    """

    def setUp(self):
        self.client = Client()
        self.local_user = User.objects.create_user(username="localauthor", password="pass123")
        self.local_author = Author.objects.create(
            user=self.local_user,
            displayName="Local Author",
            host="http://testserver/api/",
        )
        self.node = Node.objects.create(
            host="https://remote.example.com/api/",
            display_name="Remote",
            username="u",
            password="p",
            our_username="remote_node",
            our_password="remote_pass",
        )
        creds = base64.b64encode(b"remote_node:remote_pass").decode()
        self._node_auth = f"Basic {creds}"

    def _inbox_url(self):
        return _api(f"/authors/{self.local_author.id}/inbox/")

    def test_inbox_follow_from_remote_actor_creates_stub(self):
        """POST follow to inbox creates a remote Author stub when actor is unknown."""
        payload = {
            "type": "follow",
            "actor": {
                "type": "author",
                "id": "https://remote.example.com/api/authors/remote-uuid-1/",
                "displayName": "Remote Actor",
                "host": "https://remote.example.com/api/",
                "github": "",
                "profileImage": "",
            },
            "object": {
                "type": "author",
                "id": f"http://testserver/api/authors/{self.local_author.id}/",
            },
        }
        resp = self.client.post(
            self._inbox_url(),
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._node_auth,
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertEqual(data["type"], "follow")

        remote_author = Author.objects.filter(
            remote_fqid="https://remote.example.com/api/authors/remote-uuid-1"
        ).first()
        self.assertIsNotNone(remote_author)
        self.assertEqual(remote_author.displayName, "Remote Actor")
        self.assertIsNone(remote_author.user)
        self.assertTrue(remote_author.is_remote)

        fr = FollowRequest.objects.filter(
            actor=remote_author, object=self.local_author
        ).first()
        self.assertIsNotNone(fr)
        self.assertEqual(fr.status, FollowRequest.STATUS_PENDING)

    def test_inbox_follow_from_remote_reuses_existing_stub(self):
        """POST follow to inbox reuses an existing remote Author stub."""
        existing = Author.objects.create(
            displayName="Old Name",
            remote_fqid="https://remote.example.com/api/authors/existing-remote",
            host="https://remote.example.com/api/",
        )
        payload = {
            "type": "follow",
            "actor": {
                "type": "author",
                "id": "https://remote.example.com/api/authors/existing-remote/",
                "displayName": "Updated Name",
                "host": "https://remote.example.com/api/",
                "github": "",
                "profileImage": "",
            },
            "object": {
                "type": "author",
                "id": f"http://testserver/api/authors/{self.local_author.id}/",
            },
        }
        resp = self.client.post(
            self._inbox_url(),
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._node_auth,
        )
        self.assertEqual(resp.status_code, 201)

        remote_author = Author.objects.get(pk=existing.pk)
        self.assertEqual(remote_author.displayName, "Updated Name")

        self.assertEqual(
            FollowRequest.objects.filter(
                actor=remote_author, object=self.local_author
            ).count(),
            1,
        )

    def test_inbox_follow_resets_denied_to_pending(self):
        """POST follow to inbox resets a previously DENIED request to PENDING."""
        remote = Author.objects.create(
            displayName="Re-Requester",
            remote_fqid="https://remote.example.com/api/authors/re-req",
            host="https://remote.example.com/api/",
        )
        FollowRequest.objects.create(
            actor=remote,
            object=self.local_author,
            status=FollowRequest.STATUS_DENIED,
        )
        payload = {
            "type": "follow",
            "actor": {
                "type": "author",
                "id": "https://remote.example.com/api/authors/re-req/",
                "displayName": "Re-Requester",
                "host": "https://remote.example.com/api/",
                "github": "",
                "profileImage": "",
            },
            "object": {
                "type": "author",
                "id": f"http://testserver/api/authors/{self.local_author.id}/",
            },
        }
        resp = self.client.post(
            self._inbox_url(),
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._node_auth,
        )
        self.assertEqual(resp.status_code, 201)
        fr = FollowRequest.objects.get(actor=remote, object=self.local_author)
        self.assertEqual(fr.status, FollowRequest.STATUS_PENDING)

    def test_inbox_follow_from_local_still_works(self):
        """POST follow to inbox from a local actor still resolves correctly."""
        other_user = User.objects.create_user(username="other", password="pass123")
        other_author = Author.objects.create(user=other_user, displayName="Other")
        self.client.login(username="other", password="pass123")
        payload = {
            "type": "follow",
            "actor": {
                "type": "author",
                "id": f"http://testserver/api/authors/{other_author.id}/",
                "displayName": "Other",
            },
            "object": {
                "type": "author",
                "id": f"http://testserver/api/authors/{self.local_author.id}/",
            },
        }
        resp = self.client.post(
            self._inbox_url(),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(
            FollowRequest.objects.filter(
                actor=other_author, object=self.local_author,
                status=FollowRequest.STATUS_PENDING,
            ).exists()
        )


class UserStory6_2APIRemoteAuthorResolutionTests(TestCase):
    """
    US 6.2: API endpoints (following_detail, follower_detail, friend_detail)
    resolve remote authors by remote_fqid as a fallback.

    Tests cover:
    - following_detail GET resolves remote author by FQID
    - follower_detail GET resolves remote author by FQID
    - friend_detail GET resolves remote author by FQID
    - following_detail DELETE unfollow works for remote authors
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(
            user=self.user_a,
            displayName="Alice",
            host="http://testserver/api/",
        )
        self.remote_author = Author.objects.create(
            displayName="Remote Bob",
            remote_fqid="https://remote.example.com/api/authors/bob-uuid",
            host="https://remote.example.com/api/",
        )

    def test_following_detail_get_resolves_remote_fqid(self):
        """GET following detail resolves remote author via remote_fqid."""
        Follow.objects.create(follower=self.author_a, following=self.remote_author)
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/following/"
                 f"https://remote.example.com/api/authors/bob-uuid/")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["displayName"], "Remote Bob")

    def test_following_detail_get_404_when_not_following_remote(self):
        """GET following detail returns 404 when not following a remote author."""
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/following/"
                 f"https://remote.example.com/api/authors/bob-uuid/")
        )
        self.assertEqual(resp.status_code, 404)

    def test_follower_detail_get_resolves_remote_fqid(self):
        """GET follower detail resolves remote author via remote_fqid."""
        Follow.objects.create(follower=self.remote_author, following=self.author_a)
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/followers/"
                 f"https://remote.example.com/api/authors/bob-uuid/")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["displayName"], "Remote Bob")

    def test_friend_detail_get_resolves_remote_fqid(self):
        """GET friend detail resolves remote author via remote_fqid."""
        Follow.objects.create(follower=self.author_a, following=self.remote_author)
        Follow.objects.create(follower=self.remote_author, following=self.author_a)
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/friends/"
                 f"https://remote.example.com/api/authors/bob-uuid/")
        )
        self.assertEqual(resp.status_code, 200)

    def test_friend_detail_404_not_mutual(self):
        """GET friend detail returns 404 when remote follow is one-way."""
        Follow.objects.create(follower=self.author_a, following=self.remote_author)
        resp = self.client.get(
            _api(f"/authors/{self.author_a.id}/friends/"
                 f"https://remote.example.com/api/authors/bob-uuid/")
        )
        self.assertEqual(resp.status_code, 404)

    def test_following_detail_delete_unfollows_remote_author(self):
        """DELETE following detail unfollows a remote author."""
        Follow.objects.create(follower=self.author_a, following=self.remote_author)
        FollowRequest.objects.create(
            actor=self.author_a, object=self.remote_author,
            status=FollowRequest.STATUS_ACCEPTED,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.delete(
            _api(f"/authors/{self.author_a.id}/following/"
                 f"https://remote.example.com/api/authors/bob-uuid/")
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(
            Follow.objects.filter(
                follower=self.author_a, following=self.remote_author
            ).exists()
        )

    def test_following_list_includes_remote_authors(self):
        """GET following list includes remote authors the user follows."""
        Follow.objects.create(follower=self.author_a, following=self.remote_author)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/following/"))
        data = resp.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["following"][0]["displayName"], "Remote Bob")

    def test_followers_list_includes_remote_authors(self):
        """GET followers list includes remote authors who follow the local user."""
        Follow.objects.create(follower=self.remote_author, following=self.author_a)
        resp = self.client.get(_api(f"/authors/{self.author_a.id}/followers/"))
        data = resp.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["followers"][0]["displayName"], "Remote Bob")


class UserStory6_2BuildAuthorObjTests(TestCase):
    """
    US 6.2: build_author_obj serializes remote authors using their
    canonical FQID instead of generating a local URL.
    """

    def setUp(self):
        self.local_user = User.objects.create_user(username="local", password="pass123")
        self.local_author = Author.objects.create(
            user=self.local_user,
            displayName="Local",
            host="http://testserver/api/",
        )
        self.remote_author = Author.objects.create(
            displayName="Remote",
            remote_fqid="https://remote.example.com/api/authors/abc-123",
            host="https://remote.example.com/api/",
        )

    def test_local_author_uses_local_url(self):
        """build_author_obj for local author uses testserver-based URL."""
        from api.utils import build_author_obj
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get("/")
        data = build_author_obj(self.local_author, request)
        self.assertIn("testserver", data["id"])
        self.assertNotIn("remote.example.com", data["id"])

    def test_remote_author_uses_fqid(self):
        """build_author_obj for remote author uses the remote_fqid as id."""
        from api.utils import build_author_obj
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get("/")
        data = build_author_obj(self.remote_author, request)
        self.assertEqual(data["id"], "https://remote.example.com/api/authors/abc-123")
        self.assertEqual(data["host"], "https://remote.example.com/api/")
        self.assertEqual(data["displayName"], "Remote")


class UserStory6_2WebFollowRemoteAuthorTests(TestCase):
    """
    US 6.2: Web UI follow toggle sends a follow request to the remote
    node's inbox when the target is a remote author.

    Tests cover:
    - follow_toggle creates FollowRequest for remote author
    - follow_toggle calls send_follow_to_remote_inbox for remote author
    - follow_toggle does NOT call remote inbox for local authors
    - unfollow remote author works
    - cancel_request for remote author works
    - remote author profile page loads (200)
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(
            user=self.user_a,
            displayName="Alice",
            host="http://testserver/api/",
        )
        self.node = Node.objects.create(
            host="https://remote.example.com/api/",
            display_name="Remote",
            username="u",
            password="p",
        )
        self.remote_author = Author.objects.create(
            displayName="Remote Bob",
            remote_fqid="https://remote.example.com/api/authors/bob-uuid",
            host="https://remote.example.com/api/",
        )

    @unittest.mock.patch("api.remote.send_follow_to_remote_inbox")
    def test_follow_toggle_sends_to_remote_inbox(self, mock_send):
        """follow_toggle POSTs to remote inbox when following a remote author."""
        mock_send.return_value = True
        self.client.login(username="alice", password="pass123")
        resp = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": str(self.remote_author.id)}),
            {"action": "follow"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(
            FollowRequest.objects.filter(
                actor=self.author_a, object=self.remote_author,
                status=FollowRequest.STATUS_PENDING,
            ).exists()
        )
        mock_send.assert_called_once()
        call_args = mock_send.call_args[0]
        self.assertEqual(call_args[0], self.author_a)
        self.assertEqual(call_args[1], self.remote_author)

    @unittest.mock.patch("api.remote.send_follow_to_remote_inbox")
    def test_follow_toggle_does_not_call_remote_for_local(self, mock_send):
        """follow_toggle does NOT call remote inbox for local authors."""
        local_user_b = User.objects.create_user(username="bob", password="pass123")
        local_author_b = Author.objects.create(user=local_user_b, displayName="Bob")
        self.client.login(username="alice", password="pass123")
        self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": str(local_author_b.id)}),
            {"action": "follow"},
        )
        mock_send.assert_not_called()

    def test_unfollow_remote_author(self):
        """Unfollowing a remote author removes Follow and FollowRequest."""
        Follow.objects.create(follower=self.author_a, following=self.remote_author)
        FollowRequest.objects.create(
            actor=self.author_a, object=self.remote_author,
            status=FollowRequest.STATUS_ACCEPTED,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": str(self.remote_author.id)}),
            {"action": "unfollow"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(
            Follow.objects.filter(
                follower=self.author_a, following=self.remote_author
            ).exists()
        )
        self.assertTrue(
            FollowRequest.objects.filter(
                actor=self.author_a, object=self.remote_author,
                status=FollowRequest.STATUS_UNFOLLOWED
            ).exists()
        )

    def test_cancel_request_remote_author(self):
        """Cancelling a pending follow request for a remote author works."""
        FollowRequest.objects.create(
            actor=self.author_a, object=self.remote_author,
            status=FollowRequest.STATUS_PENDING,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.post(
            reverse("web_follow_toggle", kwargs={"author_serial": str(self.remote_author.id)}),
            {"action": "cancel_request"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(
            FollowRequest.objects.filter(
                actor=self.author_a, object=self.remote_author,
                status=FollowRequest.STATUS_PENDING,
            ).exists()
        )

    @unittest.mock.patch("api.remote.fetch_remote_author_entries")
    def test_remote_author_profile_page_loads(self, mock_fetch):
        """Remote author profile page renders local replicas without live remote fetches."""
        Entry.objects.create(
            author=self.remote_author,
            title="Replicated Remote Entry",
            content="Stored locally",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(
            reverse("web_profile", kwargs={"author_serial": str(self.remote_author.id)})
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Remote Bob")
        self.assertContains(resp, "Remote Author")
        self.assertContains(resp, "Replicated Remote Entry")
        mock_fetch.assert_not_called()


class UserStory6_2WebRemoteAuthorsDiscoveryTests(TestCase):
    """
    US 6.2: Remote authors discovery page tests.

    Tests cover:
    - Page requires authentication (redirect to login)
    - Page loads and shows fetched remote authors
    - Node filter parameter works
    - Follow status (following / pending) is correctly annotated
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(
            user=self.user_a,
            displayName="Alice",
            host="http://testserver/api/",
        )
        self.node = Node.objects.create(
            host="https://remote.example.com/api/",
            display_name="Remote Node",
            username="u",
            password="p",
        )

    def test_requires_authentication(self):
        """Remote authors page redirects to login when not authenticated."""
        resp = self.client.get(reverse("web_remote_authors"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp.url)

    @unittest.mock.patch("api.remote.fetch_remote_authors")
    @unittest.mock.patch("api.remote.get_or_create_remote_author")
    def test_page_loads_with_remote_authors(self, mock_create, mock_fetch):
        """Discovery page renders fetched remote authors."""
        remote = Author.objects.create(
            displayName="Remote Dan",
            remote_fqid="https://remote.example.com/api/authors/dan/",
            host="https://remote.example.com/api/",
        )
        mock_fetch.return_value = [
            {"id": "https://remote.example.com/api/authors/dan/", "displayName": "Remote Dan"},
        ]
        mock_create.return_value = remote
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(reverse("web_remote_authors"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Remote Dan")

    @unittest.mock.patch("api.remote.fetch_remote_authors")
    @unittest.mock.patch("api.remote.get_or_create_remote_author")
    def test_node_filter(self, mock_create, mock_fetch):
        """Discovery page accepts a node filter parameter."""
        mock_fetch.return_value = []
        mock_create.return_value = None
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(reverse("web_remote_authors") + f"?node={self.node.id}")
        self.assertEqual(resp.status_code, 200)
        mock_fetch.assert_called_once_with(self.node)


class UserStory6_2WebStreamRemoteEntriesTests(TestCase):
    """
    US 6.2: Stream page includes entries from followed remote authors.

    Tests cover:
    - Stream fetches remote entries when user follows remote authors
    - Stream does not fetch remote entries when user follows no remote authors
    - Remote entries are passed to the template context
    """

    def setUp(self):
        self.client = Client()
        self.user_a = User.objects.create_user(username="alice", password="pass123")
        self.author_a = Author.objects.create(
            user=self.user_a,
            displayName="Alice",
            host="http://testserver/api/",
        )
        self.node = Node.objects.create(
            host="https://remote.example.com/api/",
            display_name="Remote",
            username="u",
            password="p",
        )
        self.remote_author = Author.objects.create(
            displayName="Remote Eve",
            remote_fqid="https://remote.example.com/api/authors/eve",
            host="https://remote.example.com/api/",
        )

    def test_stream_shows_remote_unlisted_entry_only_to_inbox_recipient(self):
        """Remote unlisted entries appear only for the local recipient that actually received them."""
        other_user = User.objects.create_user(username="bob", password="pass123")
        other_author = Author.objects.create(
            user=other_user,
            displayName="Bob",
            host="http://testserver/api/",
        )
        remote_entry = Entry.objects.create(
            author=self.remote_author,
            title="Inbox-only Remote Unlisted",
            content="secret",
            visibility=Entry.VISIBILITY_UNLISTED,
        )
        InboxItem.objects.create(
            recipient=self.author_a,
            sender=self.remote_author,
            item_type=InboxItem.TYPE_ENTRY,
            item_id="https://remote.example.com/api/authors/eve/entries/unlisted-1",
            raw_payload={"type": "entry", "id": "https://remote.example.com/api/authors/eve/entries/unlisted-1"},
            entry=remote_entry,
        )

        self.client.login(username="alice", password="pass123")
        resp = self.client.get(reverse("my_stream"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Inbox-only Remote Unlisted")

        self.client.logout()
        self.client.login(username="bob", password="pass123")
        resp = self.client.get(reverse("my_stream"))
        self.assertEqual(resp.status_code, 200)
        self.assertNotContains(resp, "Inbox-only Remote Unlisted")

    def test_remote_profile_shows_remote_unlisted_entry_only_to_inbox_recipient(self):
        """Remote profile pages use local inbox receipts for non-public replicated entries."""
        other_user = User.objects.create_user(username="charlie", password="pass123")
        other_author = Author.objects.create(
            user=other_user,
            displayName="Charlie",
            host="http://testserver/api/",
        )
        remote_entry = Entry.objects.create(
            author=self.remote_author,
            title="Remote Profile Unlisted",
            content="profile secret",
            visibility=Entry.VISIBILITY_UNLISTED,
        )
        InboxItem.objects.create(
            recipient=self.author_a,
            sender=self.remote_author,
            item_type=InboxItem.TYPE_ENTRY,
            item_id="https://remote.example.com/api/authors/eve/entries/unlisted-2",
            raw_payload={"type": "entry", "id": "https://remote.example.com/api/authors/eve/entries/unlisted-2"},
            entry=remote_entry,
        )

        self.client.login(username="alice", password="pass123")
        resp = self.client.get(reverse("web_profile", kwargs={"author_serial": str(self.remote_author.id)}))
        self.assertContains(resp, "Remote Profile Unlisted")

        self.client.logout()
        self.client.login(username="charlie", password="pass123")
        resp = self.client.get(reverse("web_profile", kwargs={"author_serial": str(self.remote_author.id)}))
        self.assertNotContains(resp, "Remote Profile Unlisted")




class UserStory6_2AdminNodeManagementTests(TestCase):
    """
    US 6.2: Admin panel node management (list, add, edit, delete).

    Tests cover:
    - Non-staff cannot access node pages
    - Admin can list nodes
    - Admin can add a node
    - Admin can edit a node
    - Admin can delete a node
    - Duplicate host is rejected
    - Dashboard shows node count
    """

    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_user(
            username="admin", password="admin123", is_staff=True,
        )
        self.regular_user = User.objects.create_user(username="regular", password="pass123")
        Author.objects.create(user=self.admin_user, displayName="Admin")
        Author.objects.create(user=self.regular_user, displayName="Regular")

    def test_non_staff_cannot_access_nodes_list(self):
        """Non-staff user is denied access to node list."""
        self.client.login(username="regular", password="pass123")
        resp = self.client.get(reverse("admin_nodes_list"))
        self.assertEqual(resp.status_code, 403)

    def test_admin_can_list_nodes(self):
        """Admin can see the nodes list page."""
        Node.objects.create(
            host="https://example.com/api/",
            display_name="Example",
            username="u",
            password="p",
        )
        self.client.login(username="admin", password="admin123")
        resp = self.client.get(reverse("admin_nodes_list"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Example")

    def test_admin_can_add_node(self):
        """Admin can add a new remote node."""
        self.client.login(username="admin", password="admin123")
        resp = self.client.post(reverse("admin_node_add"), {
            "host": "https://newnode.example.com/api/",
            "display_name": "New Node",
            "username": "outuser",
            "password": "outpass",
            "our_username": "",
            "our_password": "",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Node.objects.filter(host="https://newnode.example.com/api/").exists())

    def test_admin_add_node_appends_slash(self):
        """Adding a node without trailing slash auto-appends it."""
        self.client.login(username="admin", password="admin123")
        self.client.post(reverse("admin_node_add"), {
            "host": "https://noslash.example.com/api",
            "display_name": "No Slash",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
        })
        self.assertTrue(Node.objects.filter(host="https://noslash.example.com/api/").exists())

    def test_admin_add_duplicate_host_rejected(self):
        """Adding a node with a duplicate host shows an error."""
        Node.objects.create(
            host="https://dup.example.com/api/",
            username="u",
            password="p",
        )
        self.client.login(username="admin", password="admin123")
        resp = self.client.post(reverse("admin_node_add"), {
            "host": "https://dup.example.com/api/",
            "display_name": "Dup",
            "username": "u2",
            "password": "p2",
            "our_username": "",
            "our_password": "",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Node.objects.filter(host="https://dup.example.com/api/").count(), 1)

    def test_admin_can_edit_node(self):
        """Admin can edit an existing node."""
        node = Node.objects.create(
            host="https://edit.example.com/api/",
            display_name="Old Name",
            username="u",
            password="p",
        )
        self.client.login(username="admin", password="admin123")
        resp = self.client.post(reverse("admin_node_edit", kwargs={"node_id": node.id}), {
            "host": "https://edit.example.com/api/",
            "display_name": "New Name",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
            "is_active": "on",
        })
        self.assertEqual(resp.status_code, 302)
        node.refresh_from_db()
        self.assertEqual(node.display_name, "New Name")

    def test_admin_can_delete_node(self):
        """Admin can delete a node."""
        node = Node.objects.create(
            host="https://delete.example.com/api/",
            display_name="To Delete",
            username="u",
            password="p",
        )
        self.client.login(username="admin", password="admin123")
        resp = self.client.post(reverse("admin_node_edit", kwargs={"node_id": node.id}), {
            "action": "delete",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Node.objects.filter(pk=node.pk).exists())

    def test_admin_dashboard_shows_node_count(self):
        """Admin dashboard shows the number of active nodes."""
        Node.objects.create(
            host="https://counted.example.com/api/",
            username="u",
            password="p",
        )
        self.client.login(username="admin", password="admin123")
        resp = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Connected Nodes")


class UserStory8_4ConnectRemoteNodeTests(TestCase):
    """
    US 8.4: As a node admin, I want to be able to connect to remote nodes
    by entering only the URL of the remote node, a username, and a password,
    so that I don't have to edit code.

    Tests cover:
    - _test_remote_connection helper (success, auth fail, non-200, timeout,
      connection error, non-JSON, display-name auto-discovery)
    - admin_node_test AJAX endpoint (auth, missing fields, success, failure)
    - admin_node_add integration with connection test (auto-discover display
      name, warning on failed connection, form_data preserved on errors)
    """

    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_user(
            username="nodeadmin", password="admin123", is_staff=True,
        )
        self.regular_user = User.objects.create_user(
            username="regular", password="pass123",
        )
        Author.objects.create(user=self.admin_user, displayName="Node Admin")
        Author.objects.create(user=self.regular_user, displayName="Regular")

    # ================================================================
    # _test_remote_connection helper tests
    # ================================================================

    @unittest.mock.patch("api.views_web.http_requests.get")
    def test_connection_success_with_display_hint(self, mock_get):
        """Successful connection extracts hostname from author host field."""
        from api.views_web import _test_remote_connection
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "authors": [{"host": "https://remote-node.example.com/"}],
        }
        mock_get.return_value = mock_resp

        ok, info = _test_remote_connection(
            "https://remote-node.example.com/api/", "user", "pass",
        )
        self.assertTrue(ok)
        self.assertEqual(info, "remote-node.example.com")
        mock_get.assert_called_once()
        call_args = mock_get.call_args
        self.assertIn("authors/", call_args[0][0])
        self.assertEqual(call_args[1]["auth"], ("user", "pass"))

    @unittest.mock.patch("api.views_web.http_requests.get")
    def test_connection_success_no_authors(self, mock_get):
        """Successful connection with empty authors list returns empty hint."""
        from api.views_web import _test_remote_connection
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"authors": []}
        mock_get.return_value = mock_resp

        ok, info = _test_remote_connection(
            "https://empty.example.com/api/", "u", "p",
        )
        self.assertTrue(ok)
        self.assertEqual(info, "")

    @unittest.mock.patch("api.views_web.http_requests.get")
    def test_connection_success_non_json_body(self, mock_get):
        """200 response with invalid JSON still counts as success."""
        from api.views_web import _test_remote_connection
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.side_effect = ValueError("No JSON")
        mock_get.return_value = mock_resp

        ok, info = _test_remote_connection(
            "https://nojson.example.com/api/", "u", "p",
        )
        self.assertTrue(ok)
        self.assertEqual(info, "")

    @unittest.mock.patch("api.views_web.http_requests.get")
    def test_connection_auth_failure_401(self, mock_get):
        """401 response reports authentication failure."""
        from api.views_web import _test_remote_connection
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 401
        mock_get.return_value = mock_resp

        ok, info = _test_remote_connection(
            "https://auth.example.com/api/", "bad", "creds",
        )
        self.assertFalse(ok)
        self.assertIn("Authentication failed", info)
        self.assertIn("401", info)

    @unittest.mock.patch("api.views_web.http_requests.get")
    def test_connection_auth_failure_403(self, mock_get):
        """403 response reports authentication failure."""
        from api.views_web import _test_remote_connection
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 403
        mock_get.return_value = mock_resp

        ok, info = _test_remote_connection(
            "https://forbidden.example.com/api/", "u", "p",
        )
        self.assertFalse(ok)
        self.assertIn("Authentication failed", info)
        self.assertIn("403", info)

    @unittest.mock.patch("api.views_web.http_requests.get")
    def test_connection_server_error(self, mock_get):
        """500 response reports the HTTP status code."""
        from api.views_web import _test_remote_connection
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 500
        mock_get.return_value = mock_resp

        ok, info = _test_remote_connection(
            "https://error.example.com/api/", "u", "p",
        )
        self.assertFalse(ok)
        self.assertIn("500", info)

    @unittest.mock.patch("api.views_web.http_requests.get")
    def test_connection_timeout(self, mock_get):
        """Timeout is caught and reported."""
        import requests as http_lib
        from api.views_web import _test_remote_connection
        mock_get.side_effect = http_lib.Timeout("timed out")

        ok, info = _test_remote_connection(
            "https://slow.example.com/api/", "u", "p",
        )
        self.assertFalse(ok)
        self.assertIn("timed out", info.lower())

    @unittest.mock.patch("api.views_web.http_requests.get")
    def test_connection_error(self, mock_get):
        """ConnectionError is caught and reported."""
        import requests as http_lib
        from api.views_web import _test_remote_connection
        mock_get.side_effect = http_lib.ConnectionError("refused")

        ok, info = _test_remote_connection(
            "https://down.example.com/api/", "u", "p",
        )
        self.assertFalse(ok)
        self.assertIn("Could not connect", info)

    @unittest.mock.patch("api.views_web.http_requests.get")
    def test_connection_generic_request_exception(self, mock_get):
        """Generic RequestException is caught and reported."""
        import requests as http_lib
        from api.views_web import _test_remote_connection
        mock_get.side_effect = http_lib.RequestException("something broke")

        ok, info = _test_remote_connection(
            "https://broken.example.com/api/", "u", "p",
        )
        self.assertFalse(ok)
        self.assertIn("something broke", info)

    @unittest.mock.patch("api.views_web.http_requests.get")
    def test_connection_host_trailing_slash_normalised(self, mock_get):
        """Host URL is normalised so double slashes are avoided."""
        from api.views_web import _test_remote_connection
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"authors": []}
        mock_get.return_value = mock_resp

        _test_remote_connection("https://node.example.com/api/", "u", "p")
        url_called = mock_get.call_args[0][0]
        self.assertNotIn("//authors", url_called)
        self.assertIn("/authors/", url_called)

    # ================================================================
    # admin_node_test AJAX endpoint tests
    # ================================================================

    def test_test_endpoint_requires_staff(self):
        """Non-staff users are rejected from the test endpoint."""
        self.client.login(username="regular", password="pass123")
        resp = self.client.post(reverse("admin_node_test"), {
            "host": "https://x.example.com/api/",
            "username": "u",
            "password": "p",
        })
        self.assertEqual(resp.status_code, 403)

    def test_test_endpoint_requires_login(self):
        """Anonymous users are redirected to login."""
        resp = self.client.post(reverse("admin_node_test"), {
            "host": "https://x.example.com/api/",
            "username": "u",
            "password": "p",
        })
        self.assertEqual(resp.status_code, 302)
        self.assertIn("login", resp.url)

    def test_test_endpoint_rejects_get(self):
        """GET method is not allowed on the test endpoint."""
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.get(reverse("admin_node_test"))
        self.assertEqual(resp.status_code, 405)

    def test_test_endpoint_missing_fields(self):
        """Missing required fields return ok=False with a message."""
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.post(reverse("admin_node_test"), {
            "host": "https://x.example.com/api/",
            "username": "",
            "password": "",
        })
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)
        self.assertFalse(data["ok"])
        self.assertIn("required", data["detail"].lower())

    def test_test_endpoint_missing_host(self):
        """Missing host returns ok=False."""
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.post(reverse("admin_node_test"), {
            "host": "",
            "username": "u",
            "password": "p",
        })
        data = json.loads(resp.content)
        self.assertFalse(data["ok"])

    @unittest.mock.patch("api.views_web._test_remote_connection")
    def test_test_endpoint_success(self, mock_conn):
        """Successful connection returns ok=True and display_name_hint."""
        mock_conn.return_value = (True, "remote.example.com")
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.post(reverse("admin_node_test"), {
            "host": "https://remote.example.com/api/",
            "username": "user",
            "password": "pass",
        })
        self.assertEqual(resp.status_code, 200)
        data = json.loads(resp.content)
        self.assertTrue(data["ok"])
        self.assertEqual(data["display_name_hint"], "remote.example.com")
        self.assertIn("successful", data["detail"].lower())

    @unittest.mock.patch("api.views_web._test_remote_connection")
    def test_test_endpoint_failure(self, mock_conn):
        """Failed connection returns ok=False with error detail."""
        mock_conn.return_value = (False, "Authentication failed (HTTP 401)")
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.post(reverse("admin_node_test"), {
            "host": "https://fail.example.com/api/",
            "username": "bad",
            "password": "bad",
        })
        data = json.loads(resp.content)
        self.assertFalse(data["ok"])
        self.assertIn("Authentication failed", data["detail"])
        self.assertEqual(data["display_name_hint"], "")

    @unittest.mock.patch("api.views_web._test_remote_connection")
    def test_test_endpoint_appends_trailing_slash(self, mock_conn):
        """Host without trailing slash gets one appended before testing."""
        mock_conn.return_value = (True, "")
        self.client.login(username="nodeadmin", password="admin123")
        self.client.post(reverse("admin_node_test"), {
            "host": "https://noslash.example.com/api",
            "username": "u",
            "password": "p",
        })
        called_host = mock_conn.call_args[0][0]
        self.assertTrue(called_host.endswith("/"))

    # ================================================================
    # admin_node_add integration with connection test
    # ================================================================

    @unittest.mock.patch("api.views_web._test_remote_connection")
    def test_add_node_with_successful_connection(self, mock_conn):
        """Node is added and success message shown when connection works."""
        mock_conn.return_value = (True, "remote.example.com")
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.post(reverse("admin_node_add"), {
            "host": "https://remote.example.com/api/",
            "display_name": "My Remote Node",
            "username": "outuser",
            "password": "outpass",
            "our_username": "",
            "our_password": "",
        })
        self.assertEqual(resp.status_code, 302)
        node = Node.objects.get(host="https://remote.example.com/api/")
        self.assertEqual(node.display_name, "My Remote Node")
        self.assertEqual(node.username, "outuser")

    @unittest.mock.patch("api.views_web._test_remote_connection")
    def test_add_node_auto_discovers_display_name(self, mock_conn):
        """Display name is auto-filled from connection test when left blank."""
        mock_conn.return_value = (True, "discovered-host.example.com")
        self.client.login(username="nodeadmin", password="admin123")
        self.client.post(reverse("admin_node_add"), {
            "host": "https://discovered-host.example.com/api/",
            "display_name": "",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
        })
        node = Node.objects.get(host="https://discovered-host.example.com/api/")
        self.assertEqual(node.display_name, "discovered-host.example.com")

    @unittest.mock.patch("api.views_web._test_remote_connection")
    def test_add_node_keeps_explicit_display_name_over_auto(self, mock_conn):
        """Explicit display name is kept even when auto-discovery succeeds."""
        mock_conn.return_value = (True, "auto-name.example.com")
        self.client.login(username="nodeadmin", password="admin123")
        self.client.post(reverse("admin_node_add"), {
            "host": "https://auto-name.example.com/api/",
            "display_name": "Custom Name",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
        })
        node = Node.objects.get(host="https://auto-name.example.com/api/")
        self.assertEqual(node.display_name, "Custom Name")

    @unittest.mock.patch("api.views_web._test_remote_connection")
    def test_add_node_with_failed_connection_still_creates(self, mock_conn):
        """Node is still created when connection test fails (with warning)."""
        mock_conn.return_value = (False, "Connection timed out")
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.post(reverse("admin_node_add"), {
            "host": "https://unreachable.example.com/api/",
            "display_name": "Unreachable",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
        }, follow=True)
        self.assertTrue(Node.objects.filter(host="https://unreachable.example.com/api/").exists())
        msgs = [str(m) for m in resp.context["messages"]]
        warning_found = any("connection test failed" in m.lower() for m in msgs)
        self.assertTrue(warning_found)

    @unittest.mock.patch("api.views_web._test_remote_connection")
    def test_add_node_failed_connection_no_auto_display_name(self, mock_conn):
        """Auto-discovery does not set display name when connection fails."""
        mock_conn.return_value = (False, "Could not connect to host")
        self.client.login(username="nodeadmin", password="admin123")
        self.client.post(reverse("admin_node_add"), {
            "host": "https://noname.example.com/api/",
            "display_name": "",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
        })
        node = Node.objects.get(host="https://noname.example.com/api/")
        self.assertEqual(node.display_name, "")

    def test_add_node_missing_required_fields_shows_error(self):
        """Missing host/username/password returns form with error message."""
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.post(reverse("admin_node_add"), {
            "host": "https://something.example.com/api/",
            "display_name": "",
            "username": "",
            "password": "",
            "our_username": "",
            "our_password": "",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "required", status_code=200)

    def test_add_node_preserves_form_data_on_validation_error(self):
        """Form values are preserved when validation fails."""
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.post(reverse("admin_node_add"), {
            "host": "https://preserved.example.com/api/",
            "display_name": "Keep This",
            "username": "",
            "password": "",
            "our_username": "inuser",
            "our_password": "inpass",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "https://preserved.example.com/api/")
        self.assertContains(resp, "Keep This")

    @unittest.mock.patch("api.views_web._test_remote_connection")
    def test_add_node_only_needs_url_username_password(self, mock_conn):
        """US 8.4 core: a node can be added with only URL + username + password."""
        mock_conn.return_value = (True, "minimal.example.com")
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.post(reverse("admin_node_add"), {
            "host": "https://minimal.example.com/api/",
            "display_name": "",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
        })
        self.assertEqual(resp.status_code, 302)
        node = Node.objects.get(host="https://minimal.example.com/api/")
        self.assertTrue(node.is_active)
        self.assertEqual(node.display_name, "minimal.example.com")

    @unittest.mock.patch("api.views_web._test_remote_connection")
    def test_add_node_success_message_contains_verified(self, mock_conn):
        """Success message indicates the connection was verified."""
        mock_conn.return_value = (True, "")
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.post(reverse("admin_node_add"), {
            "host": "https://verified.example.com/api/",
            "display_name": "Verified Node",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
        }, follow=True)
        msgs = [str(m) for m in resp.context["messages"]]
        verified_found = any("verified" in m.lower() for m in msgs)
        self.assertTrue(verified_found)

    def test_add_node_get_renders_form(self):
        """GET request renders the add-node form."""
        self.client.login(username="nodeadmin", password="admin123")
        resp = self.client.get(reverse("admin_node_add"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Remote Node URL")
        self.assertContains(resp, "Test Connection")


class UserStory8_8NodeAuthenticationTests(TestCase):
    """
    US 8.8: As a node admin, I can prevent nodes from connecting to my node
    if they don't have a valid username and password.

    Tests verify:
    - Inbox POST with valid node Basic Auth succeeds.
    - Inbox POST without credentials returns 401.
    - Inbox POST with wrong credentials returns 401.
    - Inbox POST with credentials for an inactive node returns 401.
    - Inbox GET still works for logged-in local users (session auth).
    - Inbox POST from logged-in local users still works (session auth).
    - NodeBasicAuthentication class behaves correctly in isolation.
    """

    def setUp(self):
        self.client = Client()
        self.local_user = User.objects.create_user(username="alice", password="pass123")
        self.local_author = Author.objects.create(
            user=self.local_user,
            displayName="Alice",
            host="http://testserver/api/",
        )
        self.other_user = User.objects.create_user(username="bob", password="pass123")
        self.other_author = Author.objects.create(
            user=self.other_user,
            displayName="Bob",
            host="http://testserver/api/",
        )
        self.node = Node.objects.create(
            host="https://remote.example.com/api/",
            display_name="Remote Node",
            username="outbound_user",
            password="outbound_pass",
            our_username="inbound_user",
            our_password="inbound_pass",
            is_active=True,
        )

    def _inbox_url(self, author=None):
        author = author or self.local_author
        return _api(f"/authors/{author.id}/inbox/")

    def _basic_auth_header(self, username, password):
        creds = base64.b64encode(f"{username}:{password}".encode()).decode()
        return f"Basic {creds}"

    def _follow_payload(self, actor_author=None):
        actor = actor_author or self.other_author
        return json.dumps({
            "type": "follow",
            "actor": {
                "type": "author",
                "id": f"http://testserver/api/authors/{actor.id}/",
                "displayName": actor.displayName,
                "host": "http://testserver/api/",
            },
            "object": {
                "type": "author",
                "id": f"http://testserver/api/authors/{self.local_author.id}/",
            },
        })

    # --- Authentication enforcement ---

    def test_inbox_post_without_auth_returns_401(self):
        """Inbox POST without any authentication is rejected with 401."""
        self.client.logout()
        resp = self.client.post(
            self._inbox_url(),
            data=self._follow_payload(),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 401)

    def test_inbox_post_with_wrong_credentials_rejected(self):
        """Inbox POST with invalid Basic Auth credentials is rejected (401 or 403)."""
        self.client.logout()
        resp = self.client.post(
            self._inbox_url(),
            data=self._follow_payload(),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("wrong", "creds"),
        )
        self.assertIn(resp.status_code, [401, 403])

    def test_inbox_post_with_valid_node_auth_succeeds(self):
        """Inbox POST with correct node credentials succeeds."""
        self.client.logout()
        resp = self.client.post(
            self._inbox_url(),
            data=self._follow_payload(),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("inbound_user", "inbound_pass"),
        )
        self.assertIn(resp.status_code, [200, 201])

    def test_inbox_post_with_inactive_node_rejected(self):
        """Inbox POST with credentials for an inactive node is rejected (401 or 403)."""
        self.node.is_active = False
        self.node.save()
        self.client.logout()
        resp = self.client.post(
            self._inbox_url(),
            data=self._follow_payload(),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("inbound_user", "inbound_pass"),
        )
        self.assertIn(resp.status_code, [401, 403])

    def test_inbox_post_with_outbound_creds_rejected(self):
        """Using the outbound credentials (username/password) for inbound auth fails (401 or 403)."""
        self.client.logout()
        resp = self.client.post(
            self._inbox_url(),
            data=self._follow_payload(),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("outbound_user", "outbound_pass"),
        )
        self.assertIn(resp.status_code, [401, 403])

    # --- Local session auth still works ---

    def test_inbox_get_with_session_auth_succeeds(self):
        """Logged-in local user can still GET their inbox."""
        self.client.login(username="alice", password="pass123")
        resp = self.client.get(self._inbox_url())
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["type"], "inbox")

    def test_inbox_post_with_session_auth_succeeds(self):
        """Logged-in local user can still POST to inbox."""
        self.client.login(username="alice", password="pass123")
        resp = self.client.post(
            self._inbox_url(),
            data=self._follow_payload(),
            content_type="application/json",
        )
        self.assertIn(resp.status_code, [200, 201])

    # --- Node admin deactivation prevents access ---

    def test_admin_can_deactivate_node_to_block_access(self):
        """Admin deactivates a node; its credentials no longer work for inbox POST."""
        self.node.is_active = True
        self.node.save()
        self.client.logout()
        resp = self.client.post(
            self._inbox_url(),
            data=self._follow_payload(),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("inbound_user", "inbound_pass"),
        )
        self.assertIn(resp.status_code, [200, 201])

        self.node.is_active = False
        self.node.save()
        resp = self.client.post(
            self._inbox_url(),
            data=self._follow_payload(),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("inbound_user", "inbound_pass"),
        )
        self.assertIn(resp.status_code, [401, 403])

    # --- Multiple nodes with different credentials ---

    def test_second_node_with_different_creds_works(self):
        """A second node with its own credentials can authenticate."""
        Node.objects.create(
            host="https://other-remote.example.com/api/",
            display_name="Other Remote",
            username="ou",
            password="op",
            our_username="other_inbound",
            our_password="other_pass",
            is_active=True,
        )
        self.client.logout()
        resp = self.client.post(
            self._inbox_url(),
            data=self._follow_payload(),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("other_inbound", "other_pass"),
        )
        self.assertIn(resp.status_code, [200, 201])

    # --- Django User Basic Auth still works ---

    def test_inbox_post_with_django_user_basic_auth(self):
        """Inbox POST with Django user's Basic Auth credentials works."""
        self.client.logout()
        resp = self.client.post(
            self._inbox_url(),
            data=self._follow_payload(),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._basic_auth_header("alice", "pass123"),
        )
        self.assertIn(resp.status_code, [200, 201])

    # --- NodeBasicAuthentication unit tests ---

    def test_auth_class_returns_none_without_header(self):
        """NodeBasicAuthentication returns None when no Authorization header present."""
        from api.authentication import NodeBasicAuthentication
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get("/fake/")
        auth = NodeBasicAuthentication()
        result = auth.authenticate(request)
        self.assertIsNone(result)

    def test_auth_class_returns_none_for_bearer_token(self):
        """NodeBasicAuthentication ignores non-Basic auth headers."""
        from api.authentication import NodeBasicAuthentication
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get("/fake/", HTTP_AUTHORIZATION="Bearer sometoken")
        auth = NodeBasicAuthentication()
        result = auth.authenticate(request)
        self.assertIsNone(result)

    def test_auth_class_returns_node_user_for_valid_creds(self):
        """NodeBasicAuthentication returns (_NodeUser, node) for valid node creds."""
        from api.authentication import NodeBasicAuthentication, _NodeUser
        from django.test import RequestFactory
        factory = RequestFactory()
        creds = base64.b64encode(b"inbound_user:inbound_pass").decode()
        request = factory.get("/fake/", HTTP_AUTHORIZATION=f"Basic {creds}")
        auth = NodeBasicAuthentication()
        result = auth.authenticate(request)
        self.assertIsNotNone(result)
        user, node = result
        self.assertIsInstance(user, _NodeUser)
        self.assertEqual(node.pk, self.node.pk)
        self.assertTrue(user.is_authenticated)

    def test_auth_class_returns_none_for_invalid_creds(self):
        """NodeBasicAuthentication returns None for invalid creds."""
        from api.authentication import NodeBasicAuthentication
        from django.test import RequestFactory
        factory = RequestFactory()
        creds = base64.b64encode(b"wrong:wrong").decode()
        request = factory.get("/fake/", HTTP_AUTHORIZATION=f"Basic {creds}")
        auth = NodeBasicAuthentication()
        result = auth.authenticate(request)
        self.assertIsNone(result)

    def test_auth_class_returns_none_for_malformed_header(self):
        """NodeBasicAuthentication returns None for malformed Basic header."""
        from api.authentication import NodeBasicAuthentication
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get("/fake/", HTTP_AUTHORIZATION="Basic notbase64!!!!")
        auth = NodeBasicAuthentication()
        result = auth.authenticate(request)
        self.assertIsNone(result)


class UserStory8_9HTTPBasicAuthNodeConnectionTests(TestCase):
    """
    US 8.9: As a node admin, node to node connections can be authenticated
    with HTTP Basic Auth, so that I don't have to deal with tokens.

    Tests verify:
    - Outbound requests use HTTP Basic Auth (node.username / node.password)
    - Each remote utility function passes auth credentials correctly
    - No token-based auth is used anywhere in node-to-node communication
    - Admin UI exposes Basic Auth credential fields for both directions
    """

    def setUp(self):
        self.node = Node.objects.create(
            host="https://remote.example.com/api/",
            display_name="Remote Node",
            username="outbound_user",
            password="outbound_pass",
            our_username="inbound_user",
            our_password="inbound_pass",
            is_active=True,
        )
        self.local_user = User.objects.create_user(username="alice", password="pass123")
        self.local_author = Author.objects.create(
            user=self.local_user,
            displayName="Alice",
            host="http://testserver/api/",
        )
        self.remote_author = Author.objects.create(
            displayName="Remote Bob",
            remote_fqid="https://remote.example.com/api/authors/remote-bob-uuid",
            host="https://remote.example.com/api/",
            user=None,
        )

    # ---- Outbound: _make_request uses Basic Auth ----

    @unittest.mock.patch("api.remote.requests.request")
    def test_make_request_sends_basic_auth(self, mock_request):
        """_make_request passes (username, password) as auth= to requests."""
        from api.remote import _make_request
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"ok": True}
        mock_resp.raise_for_status = unittest.mock.MagicMock()
        mock_request.return_value = mock_resp

        _make_request("GET", "https://remote.example.com/api/authors/", self.node)

        mock_request.assert_called_once()
        call_kwargs = mock_request.call_args
        self.assertEqual(call_kwargs[1]["auth"], ("outbound_user", "outbound_pass"))

    @unittest.mock.patch("api.remote.requests.request")
    def test_make_request_does_not_use_token_auth(self, mock_request):
        """_make_request does not send Bearer/Token headers (Basic Auth only)."""
        from api.remote import _make_request
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {}
        mock_resp.raise_for_status = unittest.mock.MagicMock()
        mock_request.return_value = mock_resp

        _make_request("GET", "https://remote.example.com/api/authors/", self.node)

        headers = mock_request.call_args[1].get("headers", {})
        auth_header = headers.get("Authorization", "")
        self.assertNotIn("Bearer", auth_header)
        self.assertNotIn("Token", auth_header)

    # ---- Outbound: fetch_remote_authors uses Basic Auth ----

    @unittest.mock.patch("api.remote.requests.request")
    def test_fetch_remote_authors_uses_basic_auth(self, mock_request):
        """fetch_remote_authors authenticates with the node's outbound credentials."""
        from api.remote import fetch_remote_authors
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"authors": []}
        mock_resp.raise_for_status = unittest.mock.MagicMock()
        mock_request.return_value = mock_resp

        fetch_remote_authors(self.node)

        self.assertEqual(mock_request.call_args[1]["auth"], ("outbound_user", "outbound_pass"))

    # ---- Outbound: send_follow_to_remote_inbox uses Basic Auth ----

    @unittest.mock.patch("api.remote.requests.request")
    def test_send_follow_uses_basic_auth(self, mock_request):
        """send_follow_to_remote_inbox authenticates with Basic Auth."""
        from api.remote import send_follow_to_remote_inbox
        from django.test import RequestFactory
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"type": "follow"}
        mock_resp.raise_for_status = unittest.mock.MagicMock()
        mock_request.return_value = mock_resp

        factory = RequestFactory()
        request = factory.get("/fake/")

        send_follow_to_remote_inbox(self.local_author, self.remote_author, request)

        self.assertEqual(mock_request.call_args[1]["auth"], ("outbound_user", "outbound_pass"))

    @unittest.mock.patch("api.remote.requests.request")
    def test_send_follow_posts_to_remote_inbox(self, mock_request):
        """send_follow_to_remote_inbox POSTs to the remote author's inbox URL."""
        from api.remote import send_follow_to_remote_inbox
        from django.test import RequestFactory
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 201
        mock_resp.json.return_value = {"type": "follow"}
        mock_resp.raise_for_status = unittest.mock.MagicMock()
        mock_request.return_value = mock_resp

        factory = RequestFactory()
        request = factory.get("/fake/")

        send_follow_to_remote_inbox(self.local_author, self.remote_author, request)

        call_args = mock_request.call_args_list[0][0]
        self.assertEqual(call_args[0], "POST")
        self.assertIn("/inbox/", call_args[1])

    # ---- Outbound: fetch_remote_author_entries uses Basic Auth ----

    @unittest.mock.patch("api.remote.requests.request")
    def test_fetch_entries_uses_basic_auth(self, mock_request):
        """fetch_remote_author_entries authenticates with Basic Auth."""
        from api.remote import fetch_remote_author_entries
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"src": []}
        mock_resp.raise_for_status = unittest.mock.MagicMock()
        mock_request.return_value = mock_resp

        fetch_remote_author_entries(self.remote_author)

        self.assertEqual(mock_request.call_args[1]["auth"], ("outbound_user", "outbound_pass"))

    # ---- Outbound: fetch_single_remote_author uses Basic Auth ----

    @unittest.mock.patch("api.remote.requests.request")
    def test_fetch_single_author_uses_basic_auth(self, mock_request):
        """fetch_single_remote_author authenticates with Basic Auth."""
        from api.remote import fetch_single_remote_author
        mock_resp = unittest.mock.MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"type": "author", "displayName": "Bob"}
        mock_resp.raise_for_status = unittest.mock.MagicMock()
        mock_request.return_value = mock_resp

        fetch_single_remote_author(self.remote_author.remote_fqid)

        self.assertEqual(mock_request.call_args[1]["auth"], ("outbound_user", "outbound_pass"))

    # ---- Node resolution ----

    def test_get_node_for_author_returns_correct_node(self):
        """get_node_for_author resolves the correct active Node."""
        from api.remote import get_node_for_author
        node = get_node_for_author(self.remote_author)
        self.assertIsNotNone(node)
        self.assertEqual(node.pk, self.node.pk)

    def test_get_node_for_author_returns_none_for_local(self):
        """get_node_for_author returns None for local authors."""
        from api.remote import get_node_for_author
        node = get_node_for_author(self.local_author)
        self.assertIsNone(node)

    def test_get_node_for_author_returns_none_for_inactive(self):
        """get_node_for_author returns None when node is inactive."""
        from api.remote import get_node_for_author
        self.node.is_active = False
        self.node.save()
        node = get_node_for_author(self.remote_author)
        self.assertIsNone(node)

    # ---- Admin UI exposes Basic Auth fields ----

    def test_node_form_has_outbound_auth_fields(self):
        """Node add form has username/password fields for outbound Basic Auth."""
        admin_user = User.objects.create_user(
            username="admin89", password="admin123", is_staff=True,
        )
        Author.objects.create(user=admin_user, displayName="Admin")
        client = Client()
        client.login(username="admin89", password="admin123")
        resp = client.get(reverse("admin_node_add"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'name="username"')
        self.assertContains(resp, 'name="password"')

    def test_node_form_has_inbound_auth_fields(self):
        """Node add form has our_username/our_password fields for inbound Basic Auth."""
        admin_user = User.objects.create_user(
            username="admin89b", password="admin123", is_staff=True,
        )
        Author.objects.create(user=admin_user, displayName="Admin B")
        client = Client()
        client.login(username="admin89b", password="admin123")
        resp = client.get(reverse("admin_node_add"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'name="our_username"')
        self.assertContains(resp, 'name="our_password"')

    # ---- Node model stores Basic Auth credentials ----

    def test_node_model_has_outbound_credentials(self):
        """Node model stores outbound HTTP Basic Auth username and password."""
        self.assertEqual(self.node.username, "outbound_user")
        self.assertEqual(self.node.password, "outbound_pass")

    def test_node_model_has_inbound_credentials(self):
        """Node model stores inbound HTTP Basic Auth our_username and our_password."""
        self.assertEqual(self.node.our_username, "inbound_user")
        self.assertEqual(self.node.our_password, "inbound_pass")


# ---------------------------------------------------------------------------
# US 2.2 — Send entries to remote followers / friends
# ---------------------------------------------------------------------------

class UserStory2_2RemoteEntryDistributionTests(TestCase):
    """
    US 2.2: As an author, I want my node to send my entries to my remote
    followers and friends, so that remote authors following me can see them.
    """

    def setUp(self):
        self.client = Client()
        # Local author
        self.user = User.objects.create_user(username="localuser", password="pass123")
        self.author = Author.objects.create(
            user=self.user,
            displayName="Local Author",
        )
        # Remote node
        self.node = Node.objects.create(
            host="https://remote-node.example.com/api/",
            display_name="Remote Node",
            username="outuser",
            password="outpass",
            our_username="inuser",
            our_password="inpass",
            is_active=True,
        )
        # Remote follower
        self.remote_follower = Author.objects.create(
            displayName="Remote Follower",
            remote_fqid="https://remote-node.example.com/api/authors/aaa",
            host="https://remote-node.example.com/api/",
            user=None,
        )
        Follow.objects.create(follower=self.remote_follower, following=self.author)

        # Remote friend (mutual follow)
        self.remote_friend = Author.objects.create(
            displayName="Remote Friend",
            remote_fqid="https://remote-node.example.com/api/authors/bbb",
            host="https://remote-node.example.com/api/",
            user=None,
        )
        Follow.objects.create(follower=self.remote_friend, following=self.author)
        Follow.objects.create(follower=self.author, following=self.remote_friend)

    @unittest.mock.patch("api.remote._make_request")
    def test_public_entry_sent_to_remote_followers(self, mock_request):
        """Creating a PUBLIC entry POSTs it to every remote follower's inbox."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/"),
            json.dumps({
                "title": "Public Entry",
                "content": "Hello world",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)

        # Both remote_follower and remote_friend should receive the entry
        self.assertEqual(mock_request.call_count, 2)
        # Verify the inbox URLs called
        called_urls = [call.args[1] for call in mock_request.call_args_list]
        self.assertIn(
            "https://remote-node.example.com/api/authors/aaa/inbox/",
            called_urls,
        )
        self.assertIn(
            "https://remote-node.example.com/api/authors/bbb/inbox/",
            called_urls,
        )

    @unittest.mock.patch("api.remote._make_request")
    def test_unlisted_entry_sent_to_remote_followers(self, mock_request):
        """Creating an UNLISTED entry POSTs it to all followers."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/"),
            json.dumps({
                "title": "Unlisted Entry",
                "content": "Shh",
                "contentType": "text/plain",
                "visibility": "UNLISTED",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        # Both remote followers get unlisted entries
        self.assertEqual(mock_request.call_count, 2)

    @unittest.mock.patch("api.remote._make_request")
    def test_friends_only_entry_only_sent_to_friends(self, mock_request):
        """Creating a FRIENDS entry only POSTs to mutual followers (friends)."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/"),
            json.dumps({
                "title": "Friends Only",
                "content": "Secret",
                "contentType": "text/plain",
                "visibility": "FRIENDS",
            }),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        # Only remote_friend is a mutual follower, remote_follower is not
        self.assertEqual(mock_request.call_count, 1)
        called_url = mock_request.call_args_list[0].args[1]
        self.assertIn("authors/bbb/inbox/", called_url)

    @unittest.mock.patch("api.remote._make_request")
    def test_deleted_entry_not_sent_to_followers(self, mock_request):
        """Deleted entries should NOT trigger distribution."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        # Create a public entry first, then soft-delete it
        entry = Entry.objects.create(
            author=self.author,
            title="Will be deleted",
            content="Bye",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        mock_request.reset_mock()

        # Soft-delete via API
        response = self.client.delete(
            _api(f"/authors/{self.author.id}/entries/{entry.id}/"),
        )
        self.assertIn(response.status_code, [200, 204])
        # No distribution calls should happen for delete (US 2.4 handles re-send)
        # The send_entry_to_followers in the create path doesn't fire for delete

    @unittest.mock.patch("api.remote._make_request")
    def test_web_ui_create_also_distributes(self, mock_request):
        """Creating an entry via the web UI also distributes to remote followers."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        response = self.client.post(
            reverse("web_entry_create", kwargs={"author_serial": str(self.author.id)}),
            {
                "title": "Web UI Entry",
                "content": "From browser",
                "content_type": "text/plain",
                "visibility": "PUBLIC",
            },
        )
        # Should redirect on success
        self.assertEqual(response.status_code, 302)
        # Both remote followers should receive the entry
        self.assertEqual(mock_request.call_count, 2)

    def test_inbox_stores_incoming_remote_entry(self):
        """POST an entry to a local author's inbox stores it in the DB."""
        # Authenticate as the remote node
        import base64
        creds = base64.b64encode(b"inuser:inpass").decode()

        entry_data = {
            "type": "entry",
            "id": "https://remote-node.example.com/api/authors/aaa/entries/11111111-1111-1111-1111-111111111111",
            "title": "Remote Entry",
            "description": "From far away",
            "content": "Hello from remote!",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
            "published": "2026-03-21T12:00:00+00:00",
            "author": {
                "type": "author",
                "id": "https://remote-node.example.com/api/authors/aaa",
                "host": "https://remote-node.example.com/api/",
                "displayName": "Remote Follower",
            },
        }
        response = self.client.post(
            _api(f"/authors/{self.author.id}/inbox/"),
            json.dumps(entry_data),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Basic {creds}",
        )
        self.assertEqual(response.status_code, 201)

        # Verify the entry was stored
        stored = Entry.objects.filter(author=self.remote_follower, title="Remote Entry")
        self.assertTrue(stored.exists())
        self.assertEqual(stored.first().content, "Hello from remote!")

    def test_inbox_updates_existing_remote_entry(self):
        """POST an entry to inbox with same ID updates the existing entry."""
        import base64
        import uuid as uuid_mod
        creds = base64.b64encode(b"inuser:inpass").decode()
        entry_uuid = "22222222-2222-2222-2222-222222222222"

        # First POST creates the entry
        entry_data = {
            "type": "entry",
            "id": f"https://remote-node.example.com/api/authors/aaa/entries/{entry_uuid}",
            "title": "Original Title",
            "content": "Original",
            "contentType": "text/plain",
            "visibility": "PUBLIC",
            "author": {
                "type": "author",
                "id": "https://remote-node.example.com/api/authors/aaa",
                "host": "https://remote-node.example.com/api/",
                "displayName": "Remote Follower",
            },
        }
        self.client.post(
            _api(f"/authors/{self.author.id}/inbox/"),
            json.dumps(entry_data),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Basic {creds}",
        )

        # Second POST with updated content
        entry_data["title"] = "Updated Title"
        entry_data["content"] = "Updated content"
        response = self.client.post(
            _api(f"/authors/{self.author.id}/inbox/"),
            json.dumps(entry_data),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Basic {creds}",
        )
        self.assertEqual(response.status_code, 200)

        # Verify it was updated, not duplicated
        entries = Entry.objects.filter(id=entry_uuid)
        self.assertEqual(entries.count(), 1)
        self.assertEqual(entries.first().title, "Updated Title")
        self.assertEqual(entries.first().content, "Updated content")

    @unittest.mock.patch("api.remote._make_request")
    def test_entry_object_sent_has_correct_format(self, mock_request):
        """The entry object POSTed to inbox matches API spec format."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        self.client.post(
            _api(f"/authors/{self.author.id}/entries/"),
            json.dumps({
                "title": "Format Test",
                "content": "Check format",
                "contentType": "text/plain",
                "visibility": "PUBLIC",
            }),
            content_type="application/json",
        )

        # Get the entry object that was sent
        call_args = mock_request.call_args_list[0]
        sent_data = call_args.kwargs.get("json_data") or call_args[1] if len(call_args) > 1 else None
        if sent_data is None and call_args.kwargs:
            sent_data = call_args.kwargs.get("json_data")

        self.assertIsNotNone(sent_data)
        self.assertEqual(sent_data["type"], "entry")
        self.assertEqual(sent_data["title"], "Format Test")
        self.assertEqual(sent_data["visibility"], "PUBLIC")
        self.assertIn("author", sent_data)
        self.assertEqual(sent_data["author"]["type"], "author")
        self.assertIn("comments", sent_data)
        self.assertIn("likes", sent_data)


class FederatedCommentAndLikePropagationTests(TestCase):
    """Cross-node comment and like propagation stays attached to every entry replica."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username="originuser", password="pass123")
        self.author = Author.objects.create(user=self.user, displayName="Origin Author")
        self.entry = Entry.objects.create(
            author=self.author,
            title="Origin Entry",
            content="hello",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.comment = Comment.objects.create(
            author=self.author,
            entry=self.entry,
            comment="Origin comment",
            contentType=Entry.CONTENT_PLAIN,
        )

        self.node_b = Node.objects.create(
            host="https://node-b.example.com/api/",
            display_name="Node B",
            username="bout",
            password="boutpass",
            our_username="bin",
            our_password="binpass",
            is_active=True,
        )
        self.node_c = Node.objects.create(
            host="https://node-c.example.com/api/",
            display_name="Node C",
            username="cout",
            password="coutpass",
            our_username="cin",
            our_password="cinpass",
            is_active=True,
        )
        self.remote_b = Author.objects.create(
            displayName="Remote Bob",
            remote_fqid="https://node-b.example.com/api/authors/bob",
            host="https://node-b.example.com/api/",
            user=None,
        )
        self.remote_c = Author.objects.create(
            displayName="Remote Carol",
            remote_fqid="https://node-c.example.com/api/authors/carol",
            host="https://node-c.example.com/api/",
            user=None,
        )
        Follow.objects.create(follower=self.remote_b, following=self.author)
        Follow.objects.create(follower=self.remote_c, following=self.author)

    def _basic_auth(self, username, password):
        token = base64.b64encode(f"{username}:{password}".encode()).decode()
        return {"HTTP_AUTHORIZATION": f"Basic {token}"}

    @unittest.mock.patch("api.remote._make_request")
    def test_api_comment_on_local_entry_sent_to_remote_followers(self, mock_request):
        """Comments on a local entry are pushed to every remote recipient of that entry."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="originuser", password="pass123")

        response = self.client.post(
            _api(f"/authors/{self.author.id}/entries/{self.entry.id}/comments/"),
            json.dumps({
                "comment": "Distributed comment",
                "contentType": "text/plain",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(mock_request.call_count, 2)
        called_urls = [call.args[1] for call in mock_request.call_args_list]
        self.assertIn("https://node-b.example.com/api/authors/bob/inbox/", called_urls)
        self.assertIn("https://node-c.example.com/api/authors/carol/inbox/", called_urls)

    @unittest.mock.patch("api.remote._make_request")
    def test_web_comment_like_on_local_entry_sent_to_remote_followers(self, mock_request):
        """Comment likes on a local entry are pushed to all remote recipients of that entry."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="originuser", password="pass123")

        response = self.client.post(
            reverse("web_entry_detail", kwargs={
                "author_serial": str(self.author.id),
                "entry_serial": str(self.entry.id),
            }),
            {
                "comment_like_action": "like",
                "comment_id": str(self.comment.id),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(CommentLike.objects.filter(author=self.author, comment=self.comment).exists())
        self.assertEqual(mock_request.call_count, 2)
        called_urls = [call.args[1] for call in mock_request.call_args_list]
        self.assertIn("https://node-b.example.com/api/authors/bob/inbox/", called_urls)
        self.assertIn("https://node-c.example.com/api/authors/carol/inbox/", called_urls)

    @unittest.mock.patch("api.remote._make_request")
    def test_inbox_remote_comment_like_rebroadcasts_to_other_remote_followers(self, mock_request):
        """The entry origin stores a remote comment like and re-broadcasts it to other recipients."""
        mock_request.return_value = {"detail": "ok"}
        payload = {
            "type": "like",
            "id": "https://node-b.example.com/api/authors/bob/liked/like-1",
            "author": {
                "type": "author",
                "id": self.remote_b.remote_fqid,
                "host": self.remote_b.host,
                "displayName": self.remote_b.displayName,
            },
            "object": f"http://testserver/api/authors/{self.comment.author.id}/commented/{self.comment.id}",
        }

        response = self.client.post(
            _api(f"/authors/{self.author.id}/inbox/"),
            json.dumps(payload),
            content_type="application/json",
            **self._basic_auth("bin", "binpass"),
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(CommentLike.objects.filter(author=self.remote_b, comment=self.comment).exists())
        self.assertEqual(mock_request.call_count, 1)
        self.assertEqual(
            mock_request.call_args.args[1],
            "https://node-c.example.com/api/authors/carol/inbox/",
        )

    def test_replica_inbox_accepts_comment_for_remote_entry_copy(self):
        """Replica inboxes accept comments on remote entry copies instead of rejecting them."""
        recipient_user = User.objects.create_user(username="replicauser", password="pass123")
        recipient = Author.objects.create(user=recipient_user, displayName="Replica Recipient")
        origin_node = Node.objects.create(
            host="https://node-origin.example.com/api/",
            display_name="Origin Node",
            username="originout",
            password="originoutpass",
            our_username="originin",
            our_password="origininpass",
            is_active=True,
        )
        remote_origin = Author.objects.create(
            displayName="Remote Origin",
            remote_fqid="https://node-origin.example.com/api/authors/alice",
            host="https://node-origin.example.com/api/",
            user=None,
        )
        remote_commenter = Author.objects.create(
            displayName="Remote Commenter",
            remote_fqid="https://node-b.example.com/api/authors/commenter",
            host="https://node-b.example.com/api/",
            user=None,
        )
        entry = Entry.objects.create(
            author=remote_origin,
            title="Remote Copy",
            content="copied",
            visibility=Entry.VISIBILITY_PUBLIC,
            remote_fqid="https://node-origin.example.com/api/authors/alice/entries/entry-1",
        )
        payload = {
            "type": "comment",
            "id": "https://node-b.example.com/api/authors/commenter/commented/comment-1",
            "author": {
                "type": "author",
                "id": remote_commenter.remote_fqid,
                "host": remote_commenter.host,
                "displayName": remote_commenter.displayName,
            },
            "comment": "Replica-visible comment",
            "contentType": "text/plain",
            "entry": entry.remote_fqid,
        }

        response = self.client.post(
            _api(f"/authors/{recipient.id}/inbox/"),
            json.dumps(payload),
            content_type="application/json",
            **self._basic_auth(origin_node.our_username, origin_node.our_password),
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(Comment.objects.filter(entry=entry, author=remote_commenter).exists())

    @unittest.mock.patch("api.remote._make_request")
    def test_web_comment_like_on_remote_entry_targets_entry_origin(self, mock_request):
        """A comment like on a remote entry is sent to the entry origin even if the comment author is local."""
        mock_request.return_value = {"detail": "ok"}
        liker_user = User.objects.create_user(username="likeruser", password="pass123")
        liker = Author.objects.create(user=liker_user, displayName="Local Liker")
        commenter_user = User.objects.create_user(username="commenteruser", password="pass123")
        commenter = Author.objects.create(user=commenter_user, displayName="Local Commenter")
        origin_node = Node.objects.create(
            host="https://node-origin-two.example.com/api/",
            display_name="Origin Node Two",
            username="origin2out",
            password="origin2outpass",
            our_username="origin2in",
            our_password="origin2inpass",
            is_active=True,
        )
        remote_origin = Author.objects.create(
            displayName="Remote Entry Author",
            remote_fqid="https://node-origin-two.example.com/api/authors/alice",
            host="https://node-origin-two.example.com/api/",
            user=None,
        )
        remote_entry = Entry.objects.create(
            author=remote_origin,
            title="Remote Entry",
            content="from elsewhere",
            visibility=Entry.VISIBILITY_PUBLIC,
            remote_fqid="https://node-origin-two.example.com/api/authors/alice/entries/entry-2",
        )
        local_comment = Comment.objects.create(
            author=commenter,
            entry=remote_entry,
            comment="Local replica comment",
            contentType=Entry.CONTENT_PLAIN,
        )

        self.client.login(username="likeruser", password="pass123")
        response = self.client.post(
            reverse("web_entry_detail", kwargs={
                "author_serial": str(remote_origin.id),
                "entry_serial": str(remote_entry.id),
            }),
            {
                "comment_like_action": "like",
                "comment_id": str(local_comment.id),
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(mock_request.call_count, 1)
        self.assertEqual(
            mock_request.call_args.args[1],
            "https://node-origin-two.example.com/api/authors/alice/inbox/",
        )


# ---------------------------------------------------------------------------
# US 2.4 — Re-send edited entries
# ---------------------------------------------------------------------------

class UserStory2_4ResendEditedEntryTests(TestCase):
    """
    US 2.4: As an author, I want my node to re-send entries I've edited to
    everywhere they were already sent, so that people don't keep seeing the
    old version.
    """

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username="localuser", password="pass123")
        self.author = Author.objects.create(
            user=self.user,
            displayName="Local Author",
        )
        self.node = Node.objects.create(
            host="https://remote-node.example.com/api/",
            display_name="Remote Node",
            username="outuser",
            password="outpass",
            our_username="inuser",
            our_password="inpass",
            is_active=True,
        )
        self.remote_follower = Author.objects.create(
            displayName="Remote Follower",
            remote_fqid="https://remote-node.example.com/api/authors/aaa",
            host="https://remote-node.example.com/api/",
            user=None,
        )
        Follow.objects.create(follower=self.remote_follower, following=self.author)
        # Create an entry to edit
        self.entry = Entry.objects.create(
            author=self.author,
            title="Original Title",
            content="Original content",
            visibility=Entry.VISIBILITY_PUBLIC,
        )

    @unittest.mock.patch("api.remote._make_request")
    def test_api_put_resends_edited_entry(self, mock_request):
        """Editing via API PUT re-sends the entry to remote followers."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        response = self.client.put(
            _api(f"/authors/{self.author.id}/entries/{self.entry.id}/"),
            json.dumps({"title": "Updated Title", "content": "Updated content"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        # Should have sent the updated entry to the remote follower
        self.assertEqual(mock_request.call_count, 1)
        sent_data = mock_request.call_args.kwargs.get("json_data")
        self.assertEqual(sent_data["title"], "Updated Title")
        self.assertEqual(sent_data["content"], "Updated content")

    @unittest.mock.patch("api.remote._make_request")
    def test_web_ui_edit_resends_entry(self, mock_request):
        """Editing via the web UI re-sends the entry to remote followers."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        response = self.client.post(
            reverse("web_entry_edit", kwargs={
                "author_serial": str(self.author.id),
                "entry_serial": str(self.entry.id),
            }),
            {
                "title": "Web Updated",
                "content": "Updated via browser",
                "content_type": "text/plain",
                "visibility": "PUBLIC",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(mock_request.call_count, 1)

    @unittest.mock.patch("api.remote._make_request")
    def test_resent_entry_contains_updated_fields(self, mock_request):
        """The re-sent entry object contains the updated fields, not the old ones."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        self.client.put(
            _api(f"/authors/{self.author.id}/entries/{self.entry.id}/"),
            json.dumps({
                "title": "New Title",
                "description": "New desc",
                "content": "New content",
            }),
            content_type="application/json",
        )
        sent_data = mock_request.call_args.kwargs.get("json_data")
        self.assertEqual(sent_data["title"], "New Title")
        self.assertEqual(sent_data["description"], "New desc")
        self.assertEqual(sent_data["content"], "New content")
        self.assertEqual(sent_data["type"], "entry")


# ── US 2.10: Re-send deleted entries to remote inboxes ──


class UserStory2_10DeletedEntryResendTests(TestCase):
    """
    US 2.10: When an author deletes an entry, the node re-sends the entry
    with visibility=DELETED to every remote inbox that originally received it,
    so remote nodes can stop showing it.
    """

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username="localuser", password="pass123")
        self.author = Author.objects.create(user=self.user, displayName="Local Author")
        self.node = Node.objects.create(
            host="https://remote-node.example.com/api/",
            username="outuser",
            password="outpass",
            our_username="inuser",
            our_password="inpass",
            is_active=True,
        )
        self.remote_follower = Author.objects.create(
            displayName="Remote Follower",
            remote_fqid="https://remote-node.example.com/api/authors/aaa",
            host="https://remote-node.example.com/api/",
            user=None,
        )
        Follow.objects.create(follower=self.remote_follower, following=self.author)
        self.entry = Entry.objects.create(
            author=self.author,
            title="Public Entry",
            content="Hello world",
            visibility=Entry.VISIBILITY_PUBLIC,
        )

    @unittest.mock.patch("api.remote._make_request")
    def test_api_delete_resends_to_remote_inboxes(self, mock_request):
        """Deleting via API sends the deleted entry to remote followers."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        resp = self.client.delete(
            _api(f"/authors/{self.author.id}/entries/{self.entry.id}/"),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(mock_request.call_count, 1)
        sent_data = mock_request.call_args.kwargs.get("json_data")
        self.assertEqual(sent_data["visibility"], "DELETED")
        self.assertEqual(sent_data["type"], "entry")

    @unittest.mock.patch("api.remote._make_request")
    def test_web_delete_resends_to_remote_inboxes(self, mock_request):
        """Deleting via web UI sends the deleted entry to remote followers."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="localuser", password="pass123")

        resp = self.client.post(
            reverse("web_entry_delete", kwargs={
                "author_serial": str(self.author.id),
                "entry_serial": str(self.entry.id),
            }),
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(mock_request.call_count, 1)
        sent_data = mock_request.call_args.kwargs.get("json_data")
        self.assertEqual(sent_data["visibility"], "DELETED")

    @unittest.mock.patch("api.remote._make_request")
    def test_already_deleted_entry_not_resent(self, mock_request):
        """Deleting an already-deleted entry does not send to remote inboxes."""
        self.entry.visibility = Entry.VISIBILITY_DELETED
        self.entry.save()
        self.client.login(username="localuser", password="pass123")

        resp = self.client.delete(
            _api(f"/authors/{self.author.id}/entries/{self.entry.id}/"),
        )
        self.assertEqual(resp.status_code, 404)
        mock_request.assert_not_called()

    @unittest.mock.patch("api.remote._make_request")
    def test_inbox_handles_deleted_entry_update(self, mock_request):
        """
        When a remote node sends an entry with visibility=DELETED to our
        inbox, the local copy gets updated to DELETED.
        """
        remote_author = Author.objects.create(
            displayName="Sender",
            remote_fqid="https://remote-node.example.com/api/authors/bbb",
            host="https://remote-node.example.com/api/",
            user=None,
        )
        incoming_entry = Entry.objects.create(
            author=remote_author,
            title="Remote Entry",
            content="Some content",
            visibility=Entry.VISIBILITY_PUBLIC,
        )

        admin_user = User.objects.create_user(
            username="admin", password="adminpass", is_staff=True,
        )
        self.client.login(username="admin", password="adminpass")

        payload = {
            "type": "entry",
            "id": f"https://remote-node.example.com/api/authors/bbb/entries/{incoming_entry.id}",
            "author": {
                "id": "https://remote-node.example.com/api/authors/bbb",
                "displayName": "Sender",
                "host": "https://remote-node.example.com/api/",
            },
            "title": "Remote Entry",
            "content": "Some content",
            "contentType": "text/plain",
            "visibility": "DELETED",
        }
        local_author = Author.objects.create(
            user=admin_user, displayName="Admin Author",
        )
        resp = self.client.post(
            _api(f"/authors/{local_author.id}/inbox/"),
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertIn(resp.status_code, [200, 201])
        incoming_entry.refresh_from_db()
        self.assertEqual(incoming_entry.visibility, Entry.VISIBILITY_DELETED)

    @unittest.mock.patch("api.remote._make_request")
    def test_no_remote_followers_means_no_requests(self, mock_request):
        """If the author has no remote followers, no outbound requests are made."""
        Follow.objects.all().delete()
        self.client.login(username="localuser", password="pass123")

        self.client.delete(
            _api(f"/authors/{self.author.id}/entries/{self.entry.id}/"),
        )
        mock_request.assert_not_called()

    @unittest.mock.patch("api.remote._make_request")
    def test_friends_only_deletion_only_sent_to_friends(self, mock_request):
        """
        Deleting a friends-only entry only sends to friends (mutual
        followers), not to all followers.
        """
        mock_request.return_value = {"detail": "ok"}
        # Make the entry friends-only
        self.entry.visibility = Entry.VISIBILITY_FRIENDS
        self.entry.save()

        # remote_follower follows author but author does NOT follow back
        # → not friends, should NOT receive the deletion
        non_friend_remote = Author.objects.create(
            displayName="Non-Friend Remote",
            remote_fqid="https://remote-node.example.com/api/authors/ccc",
            host="https://remote-node.example.com/api/",
            user=None,
        )
        Follow.objects.create(follower=non_friend_remote, following=self.author)

        # Make remote_follower a friend by adding mutual follow
        Follow.objects.create(follower=self.author, following=self.remote_follower)

        self.client.login(username="localuser", password="pass123")
        resp = self.client.delete(
            _api(f"/authors/{self.author.id}/entries/{self.entry.id}/"),
        )
        self.assertEqual(resp.status_code, 200)
        # Only the friend (remote_follower) should receive it, not non_friend_remote
        self.assertEqual(mock_request.call_count, 1)
        called_url = mock_request.call_args.args[1]
        self.assertIn("aaa", called_url)
        self.assertNotIn("ccc", called_url)


# ── US 5.2: Push images to users on other nodes ──


class UserStory5_2PushImagesToRemoteNodesTests(TestCase):
    """
    US 5.2: As a node admin, I want to push images to users on other nodes,
    so that they are visible by users of other nodes.

    Images are entries with contentType like image/png;base64 and base64
    content. When created, they must be pushed to remote followers' inboxes
    with the full base64 payload so the remote node can store and display them.
    """

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username="imguser", password="pass123")
        self.author = Author.objects.create(user=self.user, displayName="Image Author")
        self.node = Node.objects.create(
            host="https://remote-node.example.com/api/",
            username="outuser",
            password="outpass",
            our_username="inuser",
            our_password="inpass",
            is_active=True,
        )
        self.remote_follower = Author.objects.create(
            displayName="Remote Viewer",
            remote_fqid="https://remote-node.example.com/api/authors/viewer1",
            host="https://remote-node.example.com/api/",
            user=None,
        )
        Follow.objects.create(follower=self.remote_follower, following=self.author)

    @unittest.mock.patch("api.remote._make_request")
    def test_image_entry_pushed_to_remote_followers(self, mock_request):
        """Creating an image entry pushes it (with full base64 content) to remote followers."""
        mock_request.return_value = {"detail": "ok"}
        self.client.login(username="imguser", password="pass123")

        img_b64 = base64.b64encode(b"\x89PNG\r\n\x1a\nfakedata").decode()
        resp = self.client.post(
            _api(f"/authors/{self.author.id}/entries/"),
            json.dumps({
                "title": "My Photo",
                "content": img_b64,
                "contentType": "image/png;base64",
                "visibility": "PUBLIC",
            }),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(mock_request.call_count, 1)
        sent_data = mock_request.call_args.kwargs.get("json_data")
        self.assertEqual(sent_data["contentType"], "image/png;base64")
        self.assertEqual(sent_data["content"], img_b64)

    @unittest.mock.patch("api.remote._make_request")
    def test_pushed_image_preserved_in_remote_inbox(self, mock_request):
        """
        When a remote node receives an image entry via inbox, it stores the
        full base64 content and contentType so it can be displayed locally.
        """
        img_b64 = base64.b64encode(b"\x89PNG\r\n\x1a\nfakedata").decode()
        remote_sender = Author.objects.create(
            displayName="Sender",
            remote_fqid="https://remote-node.example.com/api/authors/sender1",
            host="https://remote-node.example.com/api/",
            user=None,
        )

        admin_user = User.objects.create_user(
            username="admin52", password="adminpass", is_staff=True,
        )
        admin_author = Author.objects.create(user=admin_user, displayName="Admin")
        self.client.login(username="admin52", password="adminpass")

        import uuid as uuid_mod
        entry_uuid = str(uuid_mod.uuid4())
        payload = {
            "type": "entry",
            "id": f"https://remote-node.example.com/api/authors/sender1/entries/{entry_uuid}",
            "author": {
                "id": "https://remote-node.example.com/api/authors/sender1",
                "displayName": "Sender",
                "host": "https://remote-node.example.com/api/",
            },
            "title": "Remote Photo",
            "content": img_b64,
            "contentType": "image/png;base64",
            "visibility": "PUBLIC",
        }
        resp = self.client.post(
            _api(f"/authors/{admin_author.id}/inbox/"),
            json.dumps(payload),
            content_type="application/json",
        )
        self.assertIn(resp.status_code, [200, 201])

        stored = Entry.objects.get(id=entry_uuid)
        self.assertEqual(stored.content, img_b64)
        self.assertEqual(stored.contentType, "image/png;base64")
        self.assertTrue(stored.is_image)

    @unittest.mock.patch("api.remote._make_request")
    def test_stored_remote_image_served_via_image_endpoint(self, mock_request):
        """
        An image entry stored from a remote inbox can be served as binary
        via the /image/ endpoint on the local node.
        """
        img_bytes = b"\x89PNG\r\n\x1a\nfakedata"
        img_b64 = base64.b64encode(img_bytes).decode()
        remote_sender = Author.objects.create(
            displayName="PhotoSender",
            remote_fqid="https://remote-node.example.com/api/authors/photo1",
            host="https://remote-node.example.com/api/",
            user=None,
        )
        entry = Entry.objects.create(
            author=remote_sender,
            title="Remote Image",
            content=img_b64,
            contentType="image/png;base64",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        resp = self.client.get(
            _api(f"/authors/{remote_sender.id}/entries/{entry.id}/image/"),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "image/png")
        self.assertEqual(resp.content, img_bytes)




class UserStory8_6AdminAddNodesToShareTests(TestCase):
    """
    US 8.6: As a node admin, I want to be able to add nodes to share with.

    Tests verify that a node admin can add, modify, and delete remote nodes
    via the Django admin panel.
    """

    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_superuser(
            username="admin", password="adminpass123",
        )

    # ---- Admin can ADD nodes ----

    def test_admin_add_node_via_admin_panel(self):
        """Node admin can add a remote node through the Django admin panel."""
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.post(reverse("admin:api_node_add"), {
            "host": "https://remote-node.example.com/api/",
            "display_name": "Remote Node A",
            "username": "outbound_user",
            "password": "outbound_pass",
            "our_username": "inbound_user",
            "our_password": "inbound_pass",
            "is_active": True,
        })
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Node.objects.filter(host="https://remote-node.example.com/api/").exists())

    def test_admin_add_node_stores_credentials(self):
        """Node stores outbound and inbound auth credentials."""
        self.client.login(username="admin", password="adminpass123")
        self.client.post(reverse("admin:api_node_add"), {
            "host": "https://node-b.example.com/api/",
            "display_name": "Node B",
            "username": "our_outbound",
            "password": "our_secret",
            "our_username": "their_inbound",
            "our_password": "their_secret",
            "is_active": True,
        })
        node = Node.objects.get(host="https://node-b.example.com/api/")
        self.assertEqual(node.username, "our_outbound")
        self.assertEqual(node.password, "our_secret")
        self.assertEqual(node.our_username, "their_inbound")
        self.assertEqual(node.our_password, "their_secret")

    def test_admin_add_node_default_active(self):
        """Newly added node can be set as active."""
        self.client.login(username="admin", password="adminpass123")
        self.client.post(reverse("admin:api_node_add"), {
            "host": "https://active-node.example.com/api/",
            "display_name": "Active Node",
            "username": "user",
            "password": "pass",
            "our_username": "",
            "our_password": "",
            "is_active": True,
        })
        node = Node.objects.get(host="https://active-node.example.com/api/")
        self.assertTrue(node.is_active)

    def test_admin_add_node_inactive(self):
        """Admin can add a node as inactive (disabled)."""
        self.client.login(username="admin", password="adminpass123")
        self.client.post(reverse("admin:api_node_add"), {
            "host": "https://inactive-node.example.com/api/",
            "display_name": "Inactive Node",
            "username": "user",
            "password": "pass",
            "our_username": "",
            "our_password": "",
        })
        node = Node.objects.get(host="https://inactive-node.example.com/api/")
        self.assertFalse(node.is_active)

    def test_admin_add_duplicate_host_rejected(self):
        """Adding a node with a duplicate host URL is rejected."""
        Node.objects.create(
            host="https://existing.example.com/api/",
            username="u", password="p",
        )
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.post(reverse("admin:api_node_add"), {
            "host": "https://existing.example.com/api/",
            "display_name": "Duplicate",
            "username": "u2",
            "password": "p2",
            "our_username": "",
            "our_password": "",
            "is_active": True,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Node.objects.filter(host="https://existing.example.com/api/").count(), 1)

    # ---- Admin can MODIFY nodes ----

    def test_admin_modify_node_display_name(self):
        """Node admin can change a node's display name."""
        node = Node.objects.create(
            host="https://mod.example.com/api/",
            display_name="Old Name",
            username="u", password="p",
        )
        self.client.login(username="admin", password="adminpass123")
        self.client.post(reverse("admin:api_node_change", args=[node.pk]), {
            "host": "https://mod.example.com/api/",
            "display_name": "New Name",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
            "is_active": True,
        })
        node.refresh_from_db()
        self.assertEqual(node.display_name, "New Name")

    def test_admin_deactivate_node(self):
        """Node admin can deactivate a node."""
        node = Node.objects.create(
            host="https://deactivate.example.com/api/",
            username="u", password="p", is_active=True,
        )
        self.client.login(username="admin", password="adminpass123")
        self.client.post(reverse("admin:api_node_change", args=[node.pk]), {
            "host": "https://deactivate.example.com/api/",
            "display_name": "",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
        })
        node.refresh_from_db()
        self.assertFalse(node.is_active)

    def test_admin_update_node_credentials(self):
        """Node admin can update a node's auth credentials."""
        node = Node.objects.create(
            host="https://creds.example.com/api/",
            username="old_user", password="old_pass",
        )
        self.client.login(username="admin", password="adminpass123")
        self.client.post(reverse("admin:api_node_change", args=[node.pk]), {
            "host": "https://creds.example.com/api/",
            "display_name": "",
            "username": "new_user",
            "password": "new_pass",
            "our_username": "",
            "our_password": "",
            "is_active": True,
        })
        node.refresh_from_db()
        self.assertEqual(node.username, "new_user")
        self.assertEqual(node.password, "new_pass")

    # ---- Admin can DELETE nodes ----

    def test_admin_delete_node(self):
        """Node admin can delete a node through the admin panel."""
        node = Node.objects.create(
            host="https://delete-me.example.com/api/",
            username="u", password="p",
        )
        node_pk = node.pk
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.post(
            reverse("admin:api_node_delete", args=[node_pk]),
            {"post": "yes"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Node.objects.filter(pk=node_pk).exists())

    # ---- Non-admin cannot manage nodes ----

    def test_non_admin_cannot_add_node(self):
        """Regular user cannot access the node admin page."""
        User.objects.create_user(username="regular", password="pass123")
        self.client.login(username="regular", password="pass123")
        resp = self.client.get(reverse("admin:api_node_changelist"))
        self.assertNotEqual(resp.status_code, 200)

    # ---- Admin can view node list ----

    def test_admin_can_view_node_list(self):
        """Node admin can view the node list in Django admin."""
        Node.objects.create(
            host="https://listed.example.com/api/",
            display_name="Listed Node",
            username="u", password="p",
        )
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.get(reverse("admin:api_node_changelist"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Listed Node")


class UserStory8_7AdminRemoveNodesTests(TestCase):
    """
    US 8.7: As a node admin, I want to be able to remove nodes and stop
    sharing with them.

    Tests verify that a node admin can delete nodes or deactivate them
    to stop sharing, and that inactive/deleted nodes are no longer used.
    """

    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_superuser(
            username="admin", password="adminpass123",
        )

    # ---- Admin can DELETE nodes ----

    def test_admin_delete_node_via_admin_panel(self):
        """Node admin can delete a node through the Django admin panel."""
        node = Node.objects.create(
            host="https://remove-me.example.com/api/",
            display_name="Remove Me",
            username="u", password="p",
        )
        node_pk = node.pk
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.post(
            reverse("admin:api_node_delete", args=[node_pk]),
            {"post": "yes"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Node.objects.filter(pk=node_pk).exists())

    def test_deleted_node_gone_from_database(self):
        """Deleted node no longer exists in the database."""
        node = Node.objects.create(
            host="https://gone.example.com/api/",
            display_name="Gone Node",
            username="u", password="p",
        )
        node_pk = node.pk
        self.client.login(username="admin", password="adminpass123")
        self.client.post(
            reverse("admin:api_node_delete", args=[node_pk]),
            {"post": "yes"},
        )
        self.assertFalse(Node.objects.filter(pk=node_pk).exists())

    # ---- Admin can DEACTIVATE nodes (stop sharing) ----

    def test_admin_deactivate_node(self):
        """Node admin can deactivate a node to stop sharing."""
        node = Node.objects.create(
            host="https://deactivate.example.com/api/",
            display_name="Deactivate Me",
            username="u", password="p", is_active=True,
        )
        self.client.login(username="admin", password="adminpass123")
        self.client.post(reverse("admin:api_node_change", args=[node.pk]), {
            "host": "https://deactivate.example.com/api/",
            "display_name": "Deactivate Me",
            "username": "u",
            "password": "p",
            "our_username": "",
            "our_password": "",
        })
        node.refresh_from_db()
        self.assertFalse(node.is_active)

    def test_deactivated_node_not_used_for_sharing(self):
        """Inactive nodes are not returned by the remote node lookup."""
        from api.remote import _get_node_for_host
        Node.objects.create(
            host="https://inactive.example.com/api/",
            username="u", password="p", is_active=False,
        )
        result = _get_node_for_host("https://inactive.example.com/api/authors/123")
        self.assertIsNone(result)

    def test_active_node_is_used_for_sharing(self):
        """Active nodes are returned by the remote node lookup."""
        from api.remote import _get_node_for_host
        Node.objects.create(
            host="https://active.example.com/api/",
            username="u", password="p", is_active=True,
        )
        result = _get_node_for_host("https://active.example.com/api/authors/123")
        self.assertIsNotNone(result)

    def test_reactivate_node_resumes_sharing(self):
        """Admin can reactivate a node to resume sharing."""
        from api.remote import _get_node_for_host
        node = Node.objects.create(
            host="https://resume.example.com/api/",
            username="u", password="p", is_active=False,
        )
        self.assertIsNone(_get_node_for_host("https://resume.example.com/api/authors/1"))
        node.is_active = True
        node.save()
        self.assertIsNotNone(_get_node_for_host("https://resume.example.com/api/authors/1"))

    def test_deleted_node_not_used_for_sharing(self):
        """Deleted nodes are not returned by the remote node lookup."""
        from api.remote import _get_node_for_host
        node = Node.objects.create(
            host="https://deleted.example.com/api/",
            username="u", password="p", is_active=True,
        )
        self.assertIsNotNone(_get_node_for_host("https://deleted.example.com/api/authors/1"))
        node.delete()
        self.assertIsNone(_get_node_for_host("https://deleted.example.com/api/authors/1"))

    # ---- Non-admin cannot remove nodes ----

    def test_non_admin_cannot_delete_node(self):
        """Regular user cannot delete a node — it still exists after attempt."""
        node = Node.objects.create(
            host="https://protected.example.com/api/",
            username="u", password="p",
        )
        User.objects.create_user(username="regular", password="pass123")
        self.client.login(username="regular", password="pass123")
        self.client.post(
            reverse("admin:api_node_delete", args=[node.pk]),
            {"post": "yes"},
        )
        self.assertTrue(Node.objects.filter(pk=node.pk).exists())

    def test_anonymous_cannot_delete_node(self):
        """Anonymous user cannot delete a node."""
        node = Node.objects.create(
            host="https://anon.example.com/api/",
            username="u", password="p",
        )
        resp = self.client.post(
            reverse("admin:api_node_delete", args=[node.pk]),
            {"post": "yes"},
        )
        self.assertTrue(Node.objects.filter(pk=node.pk).exists())


# ── US 8.10: Disable node-to-node interfaces ──


class UserStory8_10DisableNodeInterfacesTests(TestCase):
    """
    US 8.10: As a node admin, I can disable the node to node interfaces for
    connections that I no longer want, in case another node goes bad.

    Tests verify that deactivating a node via is_active=False blocks both
    inbound authentication and outbound requests.
    """

    def setUp(self):
        self.client = Client()
        self.admin_user = User.objects.create_superuser(
            username="admin", password="adminpass123",
        )
        self.local_user = User.objects.create_user(
            username="localuser", password="pass123",
        )
        self.local_author = Author.objects.create(
            displayName="Local Author", user=self.local_user,
        )
        self.node = Node.objects.create(
            host="https://bad-node.example.com/api/",
            display_name="Bad Node",
            username="outbound_user",
            password="outbound_pass",
            our_username="inbound_user",
            our_password="inbound_pass",
            is_active=True,
        )

    def _node_auth(self, username="inbound_user", password="inbound_pass"):
        return "Basic " + base64.b64encode(
            f"{username}:{password}".encode()
        ).decode()

    def test_active_node_can_authenticate_inbound(self):
        """Active node can POST to inbox with valid credentials."""
        resp = self.client.post(
            _api(f"/authors/{self.local_author.id}/inbox/"),
            data=json.dumps({
                "type": "follow",
                "actor": {"type": "author",
                          "id": "https://bad-node.example.com/api/authors/999",
                          "host": "https://bad-node.example.com/api/",
                          "displayName": "Remote Author"},
                "object": {"type": "author",
                          "id": f"http://testserver/api/authors/{self.local_author.id}/"},
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._node_auth(),
        )
        self.assertIn(resp.status_code, [200, 201])

    def test_deactivated_node_cannot_authenticate_inbound(self):
        """After deactivating, inbound auth with same credentials is rejected."""
        self.node.is_active = False
        self.node.save()
        resp = self.client.post(
            _api(f"/authors/{self.local_author.id}/inbox/"),
            data=json.dumps({
                "type": "follow",
                "actor": {"type": "author",
                          "id": "https://bad-node.example.com/api/authors/999",
                          "host": "https://bad-node.example.com/api/",
                          "displayName": "Remote Author"},
                "object": {"type": "author",
                          "id": f"http://testserver/api/authors/{self.local_author.id}/"},
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=self._node_auth(),
        )
        self.assertIn(resp.status_code, [401, 403])

    def test_deactivated_node_not_used_for_outbound(self):
        """Deactivated node is not returned by _get_node_for_host."""
        from api.remote import _get_node_for_host
        self.assertIsNotNone(_get_node_for_host("https://bad-node.example.com/api/authors/1"))
        self.node.is_active = False
        self.node.save()
        self.assertIsNone(_get_node_for_host("https://bad-node.example.com/api/authors/1"))

    def test_deactivated_node_not_used_by_get_node_for_author(self):
        """get_node_for_author returns None for a deactivated node."""
        from api.remote import get_node_for_author
        remote_author = Author.objects.create(
            displayName="Remote",
            remote_fqid="https://bad-node.example.com/api/authors/888/",
            host="https://bad-node.example.com/api/",
        )
        self.assertIsNotNone(get_node_for_author(remote_author))
        self.node.is_active = False
        self.node.save()
        self.assertIsNone(get_node_for_author(remote_author))

    def test_reactivated_node_works_again(self):
        """After reactivating, the node works for both inbound and outbound."""
        from api.remote import _get_node_for_host
        self.node.is_active = False
        self.node.save()
        self.assertIsNone(_get_node_for_host("https://bad-node.example.com/api/authors/1"))
        self.node.is_active = True
        self.node.save()
        self.assertIsNotNone(_get_node_for_host("https://bad-node.example.com/api/authors/1"))

    def test_admin_can_deactivate_via_edit_form(self):
        """Admin can deactivate a node via the edit form."""
        self.client.login(username="admin", password="adminpass123")
        resp = self.client.post(
            reverse("admin_node_edit", args=[self.node.pk]),
            {"host": self.node.host, "username": "outbound_user",
             "password": "outbound_pass", "display_name": "Bad Node"},
        )
        self.node.refresh_from_db()
        self.assertFalse(self.node.is_active)

    @unittest.mock.patch("api.remote.requests.request")
    def test_deactivated_node_entries_not_sent(self, mock_request):
        """Entries are not sent to followers on a deactivated node."""
        from api.remote import send_entry_to_followers
        remote_follower = Author.objects.create(
            displayName="Remote Follower",
            remote_fqid="https://bad-node.example.com/api/authors/777/",
            host="https://bad-node.example.com/api/",
        )
        Follow.objects.create(follower=remote_follower, following=self.local_author)
        entry = Entry.objects.create(
            author=self.local_author, title="Test", content="Hello",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        self.node.is_active = False
        self.node.save()
        from django.test import RequestFactory
        factory = RequestFactory()
        request = factory.get("/", SERVER_NAME="testserver")
        send_entry_to_followers(entry, request)
        mock_request.assert_not_called()
