"""
API tests for SocialDistribution.

CMPUT 404 - Project spec: https://uofa-cmput404.github.io/general/project.html
"""

from django.contrib.auth import get_user_model
from django.test import TestCase, Client

from .models import Author, Entry

User = get_user_model()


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


class AuthorEditProfileTestCase(TestCase):
    """
    User story: As an author, I want to be able to edit my profile:
    name, description, picture, and GitHub.
    """

    def setUp(self):
        self.client = Client()
        self.author = Author.objects.create(
            displayName="Editable Author",
            description="My bio",
            github="http://github.com/editable",
            profileImage="https://example.com/avatar.png",
        )
        self.staff_user = User.objects.create_user(
            username="staff",
            password="testpass123",
            is_staff=True,
        )
        self.regular_user = User.objects.create_user(
            username="regular",
            password="testpass123",
        )

    def test_edit_page_requires_login(self):
        """Edit profile redirects to login when not authenticated."""
        url = f"/authors/{self.author.id}/edit/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

    def test_staff_can_edit_any_profile(self):
        """Staff user can access edit form and save changes."""
        self.client.login(username="staff", password="testpass123")
        url = f"/authors/{self.author.id}/edit/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Editable Author")
        self.assertContains(response, "My bio")
        # POST update
        response = self.client.post(
            url,
            {
                "displayName": "Updated Name",
                "description": "New bio",
                "github": "http://github.com/new",
                "profileImage": "https://example.com/new.png",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.author.refresh_from_db()
        self.assertEqual(self.author.displayName, "Updated Name")
        self.assertEqual(self.author.description, "New bio")
        self.assertEqual(self.author.github, "http://github.com/new")

    def test_profile_shows_edit_link_for_staff(self):
        """Profile page shows Edit link when staff is logged in."""
        self.client.login(username="staff", password="testpass123")
        response = self.client.get(f"/authors/{self.author.id}/")
        self.assertContains(response, "Edit profile")

    def test_profile_hides_edit_link_when_anonymous(self):
        """Profile page does not show Edit link when not logged in."""
        response = self.client.get(f"/authors/{self.author.id}/")
        self.assertNotContains(response, "Edit profile")

    def test_linked_user_can_edit_own_profile(self):
        """Author linked to user can edit their own profile."""
        self.author.user = self.regular_user
        self.author.save()
        self.client.login(username="regular", password="testpass123")
        url = f"/authors/{self.author.id}/edit/"
        response = self.client.post(
            url,
            {
                "displayName": "My Own Name",
                "description": "",
                "github": "",
                "profileImage": "",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.author.refresh_from_db()
        self.assertEqual(self.author.displayName, "My Own Name")

    def test_regular_user_cannot_edit_unlinked_profile(self):
        """Regular user cannot edit profile they are not linked to."""
        self.client.login(username="regular", password="testpass123")
        url = f"/authors/{self.author.id}/edit/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(str(self.author.id), response["Location"])

    def test_api_put_includes_description(self):
        """PUT /api/authors/{id}/ updates description."""
        url = f"/api/authors/{self.author.id}/"
        response = self.client.put(
            url,
            data='{"displayName":"API Name","description":"API description"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["description"], "API description")
        self.author.refresh_from_db()
        self.assertEqual(self.author.description, "API description")

    def test_api_get_includes_description(self):
        """GET /api/authors/{id}/ returns description."""
        response = self.client.get(f"/api/authors/{self.author.id}/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("description", data)
        self.assertEqual(data["description"], "My bio")


class NodeHostMultipleAuthorsTestCase(TestCase):
    """
    User story: As a node admin, I want to host multiple authors on my node,
    so I can have a friendly online community.
    """

    def setUp(self):
        self.client = Client()
        self.author1 = Author.objects.create(displayName="Alice")
        self.author2 = Author.objects.create(displayName="Bob")

    def test_authors_list_page_returns_200(self):
        """GET /authors/ returns 200."""
        response = self.client.get("/authors/")
        self.assertEqual(response.status_code, 200)

    def test_authors_list_shows_all_authors(self):
        """Authors browse page lists all authors."""
        response = self.client.get("/authors/")
        self.assertContains(response, "Alice")
        self.assertContains(response, "Bob")

    def test_authors_list_links_to_profiles(self):
        """Authors list links to each author's profile."""
        response = self.client.get("/authors/")
        self.assertContains(response, f"/authors/{self.author1.id}/")
        self.assertContains(response, f"/authors/{self.author2.id}/")

    def test_signup_creates_user_and_author(self):
        """Signup creates User and linked Author."""
        response = self.client.post(
            "/accounts/signup/",
            {"username": "newuser", "password": "securepass123", "displayName": "New Author"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username="newuser").exists())
        user = User.objects.get(username="newuser")
        self.assertTrue(Author.objects.filter(user=user).exists())
        author = Author.objects.get(user=user)
        self.assertEqual(author.displayName, "New Author")

    def test_signup_redirects_authenticated(self):
        """Authenticated users are redirected from signup."""
        User.objects.create_user(username="existing", password="pass")
        self.client.login(username="existing", password="pass")
        response = self.client.get("/accounts/signup/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/")

    def test_signup_requires_username_and_password(self):
        """Signup rejects empty username or password."""
        response = self.client.post(
            "/accounts/signup/",
            {"username": "", "password": "", "displayName": ""},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "required")
        self.assertFalse(User.objects.filter(username="").exists())

    def test_signup_rejects_duplicate_username(self):
        """Signup rejects taken username."""
        User.objects.create_user(username="taken", password="pass")
        response = self.client.post(
            "/accounts/signup/",
            {"username": "taken", "password": "newpass123", "displayName": "Someone"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already taken")


class ProfilePublicEntriesTestCase(TestCase):
    """
    User story: As an author, I want my profile page to show my public entries
    (most recent first), so they can decide if they want to follow me.
    """

    def setUp(self):
        self.client = Client()
        self.author = Author.objects.create(displayName="Entry Author")

    def test_api_entries_list_returns_public_entries(self):
        """GET /api/authors/{id}/entries/ returns public entries."""
        Entry.objects.create(
            author=self.author,
            title="First Post",
            content="Hello world",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["type"], "entries")
        self.assertEqual(len(data["entries"]), 1)
        self.assertEqual(data["entries"][0]["title"], "First Post")

    def test_api_entries_excludes_non_public(self):
        """API does not return friends-only or unlisted in list."""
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
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.get(url)
        data = response.json()
        self.assertEqual(len(data["entries"]), 1)
        self.assertEqual(data["entries"][0]["title"], "Public")

    def test_profile_page_shows_public_entries(self):
        """Profile page displays author's public entries."""
        Entry.objects.create(
            author=self.author,
            title="My First Entry",
            description="A test",
            content="Content here",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        response = self.client.get(f"/authors/{self.author.id}/")
        self.assertContains(response, "Public entries")
        self.assertContains(response, "My First Entry")

    def test_entries_most_recent_first(self):
        """Entries appear most recent first."""
        e1 = Entry.objects.create(author=self.author, title="Old", visibility=Entry.VISIBILITY_PUBLIC)
        e2 = Entry.objects.create(author=self.author, title="New", visibility=Entry.VISIBILITY_PUBLIC)
        response = self.client.get(f"/api/authors/{self.author.id}/entries/")
        data = response.json()
        self.assertEqual(data["entries"][0]["title"], "New")
        self.assertEqual(data["entries"][1]["title"], "Old")

    def test_entry_detail_page(self):
        """Entry detail page at /authors/{id}/entries/{id}/ displays entry."""
        entry = Entry.objects.create(
            author=self.author,
            title="Detail Test",
            content="Full content",
            visibility=Entry.VISIBILITY_PUBLIC,
        )
        response = self.client.get(f"/authors/{self.author.id}/entries/{entry.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Detail Test")
        self.assertContains(response, "Full content")

    def test_create_entry_requires_login(self):
        """Create entry page requires authentication."""
        url = f"/authors/{self.author.id}/entries/new/"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response["Location"])

    def test_staff_can_create_entry(self):
        """Staff can create entry for any author."""
        User.objects.create_user(username="staff", password="pass", is_staff=True)
        self.client.login(username="staff", password="pass")
        url = f"/authors/{self.author.id}/entries/new/"
        response = self.client.post(
            url,
            {"title": "Staff Post", "description": "", "content": "From staff"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Entry.objects.filter(author=self.author).count(), 1)
        entry = Entry.objects.get(author=self.author)
        self.assertEqual(entry.title, "Staff Post")


class VisibilityPublicTestCase(TestCase):
    """
    User story: As an author, I want to be able to make my entries "public",
    so that everyone can see them.

    Tests cover:
    - Creating public entries via API with visibility selection
    - Public entries visible to everyone (no auth)
    - Non-public entries excluded from unauthenticated listing
    - Visibility field in API responses
    - Visibility selector in web form
    - Auth required to create entries via API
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
        self.staff_user = User.objects.create_user(
            username="staff",
            password="testpass123",
            is_staff=True,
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
        other_user = User.objects.create_user(username="other", password="pass")
        self.client.login(username="other", password="pass")
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.post(
            url,
            data='{"title":"Hijack","content":"Not allowed"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Entry.objects.count(), 0)

    def test_api_staff_can_create_entry_for_any_author(self):
        """Staff can create entries for any author via API."""
        self.client.login(username="staff", password="testpass123")
        url = f"/api/authors/{self.author.id}/entries/"
        response = self.client.post(
            url,
            data='{"title":"Staff Entry","content":"From staff","visibility":"PUBLIC"}',
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Entry.objects.filter(author=self.author).count(), 1)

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
        self.assertEqual(len(data["entries"]), 1)
        self.assertEqual(data["entries"][0]["title"], "Public Post")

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
        self.assertEqual(len(data["entries"]), 1)
        self.assertEqual(data["entries"][0]["title"], "Public")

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
        entry_data = data["entries"][0]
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

