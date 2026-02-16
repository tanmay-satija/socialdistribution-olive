"""
API tests for SocialDistribution.

Add tests for each user story as you implement them.
"""

from django.test import TestCase, Client


class APIRootTestCase(TestCase):
    """Minimal test to verify API structure is reachable."""

    def setUp(self):
        self.client = Client()

    def test_authors_list_returns_501(self):
        """API /api/authors/ is reachable (placeholder returns 501)."""
        response = self.client.get("/api/authors/")
        self.assertEqual(response.status_code, 501)
