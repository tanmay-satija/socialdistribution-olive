"""
Web views for SocialDistribution.

CMPUT 404 - User story: As an author, I want a public page with my profile
information, so that I can link people to it.
"""

from django.shortcuts import get_object_or_404, render

from api.models import Author


def home(request):
    """Landing page."""
    return render(request, "base.html")


def author_profile(request, author_id):
    """
    Public profile page at /authors/{id}/.

    User story: As an author, I want a public page with my profile information,
    so that I can link people to it.
    """
    author = get_object_or_404(Author, pk=author_id)
    return render(request, "author_profile.html", {"author": author})
