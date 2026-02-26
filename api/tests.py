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
        user = User.objects.create_user(username="viewer", password="pass")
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
