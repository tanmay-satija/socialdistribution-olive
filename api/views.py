"""
API views for SocialDistribution.

CMPUT 404 - Project spec: https://uofa-cmput404.github.io/general/project.html
"""

import json

from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods

from .models import Author, Entry
from .serializers import author_to_json, entry_to_json


def _not_implemented(request, *args, **kwargs):
    """Placeholder for unimplemented endpoints."""
    return JsonResponse(
        {"detail": "Not implemented - add user story logic here"},
        status=501,
    )


# --- Authors API (User story: consistent identity per node) ---

@require_http_methods(["GET"])
def authors_list(request):
    """
    GET /api/authors/

    Retrieve all profiles on the node (paginated).
    Spec: page, size (1-based indexing).
    """
    authors_qs = Author.objects.all()
    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    paginator = Paginator(authors_qs, size)
    page = paginator.get_page(page_num)
    authors = [author_to_json(a, request) for a in page.object_list]
    return JsonResponse({
        "type": "authors",
        "authors": authors,
    })


@require_http_methods(["GET", "PUT"])
def author_detail(request, author_serial):
    """
    GET /api/authors/{AUTHOR_SERIAL}/ - retrieve profile
    PUT /api/authors/{AUTHOR_SERIAL}/ - update profile

    User story: Consistent identity per node - URLs stay stable.
    """
    try:
        author = Author.objects.get(pk=author_serial)
    except (Author.DoesNotExist, ValueError):
        return JsonResponse({"detail": "Not found."}, status=404)

    if request.method == "GET":
        return JsonResponse(author_to_json(author, request))

    if request.method == "PUT":
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({"detail": "Invalid JSON."}, status=400)
        if "displayName" in data:
            author.displayName = str(data["displayName"])[:255]
        if "description" in data:
            author.description = str(data["description"])[:2000]
        if "github" in data:
            author.github = str(data["github"])[:500]
        if "profileImage" in data:
            author.profileImage = str(data["profileImage"])[:500]
        author.save()
        return JsonResponse(author_to_json(author, request))

# Following
following_list = _not_implemented
following_detail = _not_implemented

# Followers
followers_list = _not_implemented
follower_detail = _not_implemented

# Follow requests
follow_requests_list = _not_implemented

# Inbox
inbox_post = _not_implemented

# Entries
@require_http_methods(["GET", "POST"])
def author_entries_list(request, author_serial):
    """
    GET /api/authors/{id}/entries/ - list public entries (most recent first).
    POST /api/authors/{id}/entries/ - create a new entry (authenticated).

    User story: As an author, I want to be able to make my entries "public",
    so that everyone can see them.
    """
    try:
        author = Author.objects.get(pk=author_serial)
    except (Author.DoesNotExist, ValueError):
        return JsonResponse({"detail": "Not found."}, status=404)

    if request.method == "GET":
        entries_qs = Entry.objects.filter(
            author=author,
            visibility=Entry.VISIBILITY_PUBLIC,
        ).order_by("-published")
        page_num = max(1, int(request.GET.get("page", 1)))
        size = max(1, min(50, int(request.GET.get("size", 10))))
        paginator = Paginator(entries_qs, size)
        page = paginator.get_page(page_num)
        entries = [entry_to_json(e, request) for e in page.object_list]
        return JsonResponse({
            "type": "entries",
            "entries": entries,
        })

    # POST: create a new entry
    if not request.user.is_authenticated:
        return JsonResponse({"detail": "Authentication required."}, status=403)
    # Only the linked author or staff may create entries for this author.
    is_owner = getattr(author, "user_id", None) == request.user.pk
    if not is_owner and not request.user.is_staff:
        return JsonResponse({"detail": "Forbidden."}, status=403)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON."}, status=400)

    title = str(data.get("title", ""))[:255]
    description = str(data.get("description", ""))[:500]
    content = str(data.get("content", ""))

    # Validate visibility (default PUBLIC).
    valid_visibility = {
        Entry.VISIBILITY_PUBLIC,
        Entry.VISIBILITY_UNLISTED,
        Entry.VISIBILITY_FRIENDS,
    }
    visibility = data.get("visibility", Entry.VISIBILITY_PUBLIC)
    if visibility not in valid_visibility:
        visibility = Entry.VISIBILITY_PUBLIC

    # Validate contentType (default plain text).
    valid_content_types = {Entry.CONTENT_PLAIN, Entry.CONTENT_MARKDOWN}
    content_type = data.get("contentType", Entry.CONTENT_PLAIN)
    if content_type not in valid_content_types:
        content_type = Entry.CONTENT_PLAIN

    entry = Entry.objects.create(
        author=author,
        title=title,
        description=description,
        content=content,
        contentType=content_type,
        visibility=visibility,
    )
    return JsonResponse(entry_to_json(entry, request), status=201)


@require_http_methods(["GET"])
def author_entry_detail(request, author_serial, entry_serial):
    """
    GET /api/authors/{id}/entries/{id}/ - get a single public entry.
    """
    try:
        author = Author.objects.get(pk=author_serial)
        entry = Entry.objects.get(pk=entry_serial, author=author)
    except (Author.DoesNotExist, Entry.DoesNotExist, ValueError):
        return JsonResponse({"detail": "Not found."}, status=404)
    if entry.visibility != Entry.VISIBILITY_PUBLIC and entry.visibility != Entry.VISIBILITY_UNLISTED:
        return JsonResponse({"detail": "Not found."}, status=404)
    return JsonResponse(entry_to_json(entry, request))


entry_image = _not_implemented

# Comments
entry_comments_list = _not_implemented
entry_comment_detail = _not_implemented
comment_likes_list = _not_implemented

# Likes
entry_likes_list = _not_implemented

# Commented / Liked
commented_list = _not_implemented
commented_detail = _not_implemented
liked_list = _not_implemented
liked_detail = _not_implemented

# By FQID
entry_by_fqid = _not_implemented
entry_image_by_fqid = _not_implemented
entry_comments_by_fqid = _not_implemented
entry_likes_by_fqid = _not_implemented
comment_by_fqid = _not_implemented
like_by_fqid = _not_implemented
