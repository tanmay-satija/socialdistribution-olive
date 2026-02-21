"""
Web views for SocialDistribution.

CMPUT 404 - User story: As an author, I want a public page with my profile
information, so that I can link people to it.
User story: As an author, I want to be able to edit my profile.
"""

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from api.models import Author


def _can_edit_author(request, author):
    """True if the authenticated user may edit this author."""
    if not request.user.is_authenticated:
        return False
    if request.user.is_staff:
        return True
    return getattr(author, "user_id", None) == request.user.pk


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
    can_edit = _can_edit_author(request, author)
    return render(
        request,
        "author_profile.html",
        {"author": author, "can_edit": can_edit},
    )


@login_required
def edit_author_profile(request, author_id):
    """
    Edit profile form at /authors/{id}/edit/.

    User story: As an author, I want to be able to edit my profile:
    name, description, picture, and GitHub.
    """
    author = get_object_or_404(Author, pk=author_id)
    if not _can_edit_author(request, author):
        return redirect("author_profile", author_id=author.id)

    if request.method == "POST":
        author.displayName = (request.POST.get("displayName") or "")[:255]
        author.description = (request.POST.get("description") or "")[:2000]
        author.github = (request.POST.get("github") or "")[:500]
        author.profileImage = (request.POST.get("profileImage") or "")[:500]
        author.save()
        return redirect("author_profile", author_id=author.id)

    return render(request, "edit_author_profile.html", {"author": author})
