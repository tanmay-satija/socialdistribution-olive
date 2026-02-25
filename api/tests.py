"""
API tests for SocialDistribution.

User stories #7, #8, #10, #12, #13, #14: profile management, make entries,
edit entries, plain text, CommonMark, image entries.
"""

import base64
import json
from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.urls import reverse

from .models import Author, Entry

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
