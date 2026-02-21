"""
API tests for SocialDistribution.

CMPUT 404 - Project spec: https://uofa-cmput404.github.io/general/project.html
"""

from django.test import TestCase, Client

from .models import Author


class APIRootTestCase(TestCase):
    """Minimal test to verify API structure is reachable."""

    def setUp(self):
        self.client = Client()

    def test_authors_list_reachable(self):
        """API /api/authors/ is reachable."""
        response = self.client.get("/api/authors/")
        self.assertEqual(response.status_code, 200)


class AuthorConsistentIdentityTestCase(TestCase):
    """
    User story: As an author, I want a consistent identity per node,
    so that URLs to me/my entries are predictable and don't stop working.
    """

    def setUp(self):
        self.client = Client()
        self.author = Author.objects.create(
            displayName="Test Author",
            github="http://github.com/test",
            profileImage="https://example.com/avatar.png",
        )

    def test_authors_list_returns_spec_format(self):
        """GET /api/authors/ returns type 'authors' and authors array."""
        response = self.client.get("/api/authors/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "authors")
        self.assertIn("authors", data)
        self.assertIsInstance(data["authors"], list)

    def test_authors_list_pagination(self):
        """GET /api/authors/ supports page and size (spec: paginated)."""
        response = self.client.get("/api/authors/?page=1&size=5")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("authors", data)

    def test_authors_list_includes_author(self):
        """GET /api/authors/ includes created author."""
        response = self.client.get("/api/authors/")
        data = response.json()
        self.assertGreaterEqual(len(data["authors"]), 1)
        author_data = next(
            (a for a in data["authors"] if a["displayName"] == "Test Author"),
            None,
        )
        self.assertIsNotNone(author_data)

    def test_author_object_has_required_fields(self):
        """Author JSON has type, id, host, displayName, github, profileImage, web."""
        response = self.client.get("/api/authors/")
        data = response.json()
        author_data = next(
            (a for a in data["authors"] if a["displayName"] == "Test Author"),
            None,
        )
        self.assertIsNotNone(author_data)
        for field in ("type", "id", "host", "displayName", "github", "profileImage", "web"):
            self.assertIn(field, author_data, f"Missing field: {field}")

    def test_author_id_is_full_url(self):
        """Author id is full URL (FQID per spec)."""
        response = self.client.get("/api/authors/")
        data = response.json()
        author_data = next(
            (a for a in data["authors"] if a["displayName"] == "Test Author"),
            None,
        )
        self.assertTrue(author_data["id"].startswith("http"))
        self.assertIn("/api/authors/", author_data["id"])
        self.assertIn(str(self.author.id), author_data["id"])

    def test_author_detail_get(self):
        """GET /api/authors/{id}/ returns author profile."""
        url = f"/api/authors/{self.author.id}/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "author")
        self.assertEqual(data["displayName"], "Test Author")
        self.assertEqual(data["github"], "http://github.com/test")

    def test_author_detail_404_for_invalid_id(self):
        """GET /api/authors/{bad_id}/ returns 404."""
        response = self.client.get("/api/authors/00000000-0000-0000-0000-000000000000/")
        self.assertEqual(response.status_code, 404)

    def test_author_detail_put_updates_profile(self):
        """PUT /api/authors/{id}/ updates displayName, github, profileImage."""
        url = f"/api/authors/{self.author.id}/"
        response = self.client.put(
            url,
            data='{"displayName":"Updated Name","github":"http://github.com/new"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["displayName"], "Updated Name")
        self.assertEqual(data["github"], "http://github.com/new")
        self.author.refresh_from_db()
        self.assertEqual(self.author.displayName, "Updated Name")

    def test_url_stays_stable_after_update(self):
        """Author URL (id) does not change after profile update."""
        url = f"/api/authors/{self.author.id}/"
        r1 = self.client.get(url)
        id_before = r1.json()["id"]
        self.client.put(
            url,
            data='{"displayName":"Updated"}',
            content_type="application/json",
        )
        r2 = self.client.get(url)
        id_after = r2.json()["id"]
        self.assertEqual(id_before, id_after, "URL must stay consistent per user story")


class AuthorPublicProfileTestCase(TestCase):
    """
    User story: As an author, I want a public page with my profile information,
    so that I can link people to it.
    """

    def setUp(self):
        self.client = Client()
        self.author = Author.objects.create(
            displayName="Profile Test Author",
            github="http://github.com/profiletest",
            profileImage="https://example.com/me.png",
        )

    def test_profile_page_returns_200(self):
        """GET /authors/{id}/ returns 200."""
        url = f"/authors/{self.author.id}/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_profile_page_shows_display_name(self):
        """Profile page contains author display name."""
        response = self.client.get(f"/authors/{self.author.id}/")
        self.assertContains(response, "Profile Test Author")

    def test_profile_page_shows_github_link(self):
        """Profile page contains GitHub link when set."""
        response = self.client.get(f"/authors/{self.author.id}/")
        self.assertContains(response, "http://github.com/profiletest")

    def test_profile_page_404_for_invalid_id(self):
        """Profile page returns 404 for non-existent author."""
        response = self.client.get("/authors/00000000-0000-0000-0000-000000000000/")
        self.assertEqual(response.status_code, 404)
