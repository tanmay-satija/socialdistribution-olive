"""
Web views for SocialDistribution.

CMPUT 404 - User story: As an author, I want a public page with my profile
information, so that I can link people to it.
User story: As an author, I want to be able to edit my profile.
User story: As a node admin, I want to host multiple authors on my node.
"""

from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from api.models import Author, Entry

User = get_user_model()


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


def authors_list(request):
    """
    Browse all authors on this node.

    User story: As a node admin, I want to host multiple authors on my node,
    so I can have a friendly online community.
    """
    authors = Author.objects.all().order_by("displayName")
    return render(request, "authors_list.html", {"authors": authors})


def author_profile(request, author_id):
    """
    Public profile page at /authors/{id}/.

    User story: As an author, I want a public page with my profile information,
    so that I can link people to it.
    User story: As an author, I want my profile page to show my public entries
    (most recent first), so they can decide if they want to follow me.
    """
    author = get_object_or_404(Author, pk=author_id)
    can_edit = _can_edit_author(request, author)
    entries = list(
        Entry.objects.filter(
            author=author,
            visibility="PUBLIC",
        ).order_by("-published")[:20]
    )
    return render(
        request,
        "author_profile.html",
        {"author": author, "can_edit": can_edit, "entries": entries},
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


def signup(request):
    """
    Register as a new author on this node.

    User story: As a node admin, I want to host multiple authors on my node.
    Creates a User and linked Author so new members join the community.
    """
    if request.user.is_authenticated:
        return redirect("/")
    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password")
        display_name = (request.POST.get("displayName") or username)[:255]
        if not username or not password:
            return render(
                request,
                "signup.html",
                {"error": "Username and password are required.", "username": username},
            )
        if User.objects.filter(username=username).exists():
            return render(
                request,
                "signup.html",
                {"error": "That username is already taken.", "username": username},
            )
        user = User.objects.create_user(username=username, password=password)
        author = Author.objects.create(
            displayName=display_name,
            user=user,
        )
        login(request, user)
        return redirect("author_profile", author_id=author.id)
    return render(request, "signup.html", {})


@login_required
def create_entry(request, author_id):
    """
    Create a new public entry for an author.
    User story: Profile page shows public entries - authors need a way to create them.
    """
    author = get_object_or_404(Author, pk=author_id)
    if not _can_edit_author(request, author):
        return redirect("author_profile", author_id=author.id)

    if request.method == "POST":
        title = (request.POST.get("title") or "")[:255]
        description = (request.POST.get("description") or "")[:500]
        content = request.POST.get("content") or ""

        # Read visibility from form; default to PUBLIC.
        VALID_VISIBILITY = {Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED, Entry.VISIBILITY_FRIENDS}
        visibility = request.POST.get("visibility", Entry.VISIBILITY_PUBLIC)
        if visibility not in VALID_VISIBILITY:
            visibility = Entry.VISIBILITY_PUBLIC

        # Read contentType from form; default to plain text.
        VALID_CONTENT_TYPES = {Entry.CONTENT_PLAIN, Entry.CONTENT_MARKDOWN}
        content_type = request.POST.get("contentType", Entry.CONTENT_PLAIN)
        if content_type not in VALID_CONTENT_TYPES:
            content_type = Entry.CONTENT_PLAIN

        Entry.objects.create(
            author=author,
            title=title,
            description=description,
            content=content,
            contentType=content_type,
            visibility=visibility,
        )
        return redirect("author_profile", author_id=author.id)

    return render(request, "create_entry.html", {"author": author})


def entry_detail(request, author_id, entry_id):
    """
    Public entry page at /authors/{id}/entries/{id}/.
    """
    author = get_object_or_404(Author, pk=author_id)
    entry = get_object_or_404(Entry, pk=entry_id, author=author)
    if entry.visibility != Entry.VISIBILITY_PUBLIC and entry.visibility != Entry.VISIBILITY_UNLISTED:
        return redirect("author_profile", author_id=author.id)
    return render(request, "entry_detail.html", {"author": author, "entry": entry})
