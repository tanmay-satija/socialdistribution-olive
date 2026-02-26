"""
API views for SocialDistribution.

User stories: #7 profile management, #8 make entries, #10 edit entries,
#12 CommonMark, #13 plain text, #14 image entries.
"""

import base64
import json
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods
from django.shortcuts import get_object_or_404

from .models import Author, Entry
from .utils import build_author_obj, build_entry_obj

User = get_user_model()


def _not_implemented(request, *args, **kwargs):
    return JsonResponse(
        {"detail": "Not implemented - add user story logic here"},
        status=501,
    )


def _get_request_author(request):
    """Return Author for request.user if linked, else None."""
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return None
    return getattr(request.user, "author_profile", None)


def _author_can_edit(request, author):
    """True if request is from the author (local, authenticated as that author)."""
    req_author = _get_request_author(request)
    return req_author is not None and req_author.pk == author.pk


# ----- Authors -----


@require_http_methods(["GET"])
def authors_list(request):
    """GET [local, remote]: retrieve all profiles (paginated). User stories: identity, multiple authors."""
    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    qs = Author.objects.all().order_by("displayName")
    paginator = Paginator(qs, size)
    page = paginator.get_page(page_num)
    authors = [build_author_obj(a, request) for a in page.object_list]
    return JsonResponse({
        "type": "authors",
        "authors": authors,
        "page_number": page_num,
        "size": size,
        "count": paginator.count,
    })


@require_http_methods(["GET", "PUT"])
def author_detail(request, author_serial):
    """GET [local]: profile. PUT [local]: update profile (auth as that author). User story #7."""
    author = get_object_or_404(Author, id=author_serial)
    if request.method == "GET":
        return JsonResponse(build_author_obj(author, request))
    if request.method == "PUT":
        if not _author_can_edit(request, author):
            return JsonResponse({"detail": "Authentication required to update this author."}, status=403)
        try:
            body = json.loads(request.body) if request.body else {}
        except json.JSONDecodeError:
            return JsonResponse({"detail": "Invalid JSON"}, status=400)
        if "displayName" in body:
            author.displayName = str(body["displayName"])[:255]
        if "description" in body:
            author.description = str(body["description"])[:2000]
        if "github" in body:
            author.github = str(body["github"])[:255]
        if "profileImage" in body:
            author.profileImage = str(body["profileImage"])[:512]
        author.save()
        return JsonResponse(build_author_obj(author, request))


# ----- Entries (#8 make, #10 edit, #12 CommonMark, #13 plain, #14 image) -----


@require_http_methods(["GET", "POST"])
def author_entries_list(request, author_serial):
    """GET: entries (public only if not auth as author). POST: create entry (auth as author)."""
    author = get_object_or_404(Author, id=author_serial)
    if request.method == "GET":
        qs = Entry.objects.filter(author=author).order_by("-published")
        req_author = _get_request_author(request)
        if req_author is None or req_author.pk != author.pk:
            qs = qs.filter(visibility=Entry.VISIBILITY_PUBLIC)
        page_num = max(1, int(request.GET.get("page", 1)))
        size = max(1, min(100, int(request.GET.get("size", 10))))
        paginator = Paginator(qs, size)
        page = paginator.get_page(page_num)
        entries = [build_entry_obj(e, request, include_comments_likes=True) for e in page.object_list]
        return JsonResponse({
            "type": "entries",
            "page_number": page_num,
            "size": size,
            "count": paginator.count,
            "src": entries,
        })
    if request.method == "POST":
        if not _author_can_edit(request, author):
            return JsonResponse({"detail": "Authentication required to create entries."}, status=403)
        try:
            body = json.loads(request.body) if request.body else {}
        except json.JSONDecodeError:
            return JsonResponse({"detail": "Invalid JSON"}, status=400)
        title = body.get("title", "")
        description = body.get("description", "")
        content = body.get("content", "")
        content_type = body.get("contentType", Entry.CONTENT_PLAIN)
        visibility = body.get("visibility", Entry.VISIBILITY_PUBLIC)
        if visibility not in dict(Entry.VISIBILITY_CHOICES):
            visibility = Entry.VISIBILITY_PUBLIC
        entry = Entry.objects.create(
            author=author,
            title=title[:255],
            description=description[:255],
            content=content,
            contentType=content_type[:50],
            visibility=visibility,
        )
        return JsonResponse(build_entry_obj(entry, request), status=201)


@require_http_methods(["GET", "PUT", "DELETE"])
def author_entry_detail(request, author_serial, entry_serial):
    """GET: single entry. PUT: update entry (auth as author). DELETE: local only (not in 6 stories)."""
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)
    if request.method == "GET":
        req_author = _get_request_author(request)
        is_author = req_author is not None and req_author.pk == author.pk
        if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author:
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)
        return JsonResponse(build_entry_obj(entry, request, include_comments_likes=True))
    if request.method == "PUT":
        if not _author_can_edit(request, author):
            return JsonResponse({"detail": "Authentication required to edit this entry."}, status=403)
        try:
            body = json.loads(request.body) if request.body else {}
        except json.JSONDecodeError:
            return JsonResponse({"detail": "Invalid JSON"}, status=400)
        if "title" in body:
            entry.title = str(body["title"])[:255]
        if "description" in body:
            entry.description = str(body["description"])[:255]
        if "content" in body:
            entry.content = body["content"]
        if "contentType" in body:
            entry.contentType = str(body["contentType"])[:50]
        if "visibility" in body and body["visibility"] in dict(Entry.VISIBILITY_CHOICES):
            entry.visibility = body["visibility"]
        entry.save()
        return JsonResponse(build_entry_obj(entry, request, include_comments_likes=True))
    return _not_implemented(request, author_serial=author_serial, entry_serial=entry_serial)


@require_http_methods(["GET"])
def entry_image(request, author_serial, entry_serial):
    """GET: image entry as binary. Return 404 if not an image. User story #14."""
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)
    if not _author_can_edit(request, author) and entry.visibility != Entry.VISIBILITY_PUBLIC:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if not entry.is_image:
        return JsonResponse({"detail": "Entry is not an image."}, status=404)
    try:
        raw = base64.b64decode(entry.content, validate=True)
    except Exception:
        return JsonResponse({"detail": "Invalid base64 content."}, status=400)
    if "png" in entry.contentType:
        ct = "image/png"
    elif "jpeg" in entry.contentType or "jpg" in entry.contentType:
        ct = "image/jpeg"
    else:
        ct = "application/octet-stream"
    return HttpResponse(raw, content_type=ct)


# ----- Unchanged placeholders -----

following_list = _not_implemented
following_detail = _not_implemented
followers_list = _not_implemented
follower_detail = _not_implemented
follow_requests_list = _not_implemented
inbox_post = _not_implemented
entry_comments_list = _not_implemented
entry_comment_detail = _not_implemented
comment_likes_list = _not_implemented
entry_likes_list = _not_implemented
commented_list = _not_implemented
commented_detail = _not_implemented
liked_list = _not_implemented
liked_detail = _not_implemented
entry_by_fqid = _not_implemented
entry_image_by_fqid = _not_implemented
entry_comments_by_fqid = _not_implemented
entry_likes_by_fqid = _not_implemented
comment_by_fqid = _not_implemented
like_by_fqid = _not_implemented
