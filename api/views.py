"""
API views for SocialDistribution.

User stories: #7 profile management, #8 make entries, #10 edit entries,
#12 CommonMark, #13 plain text, #14 image entries.
"""

import base64
import hashlib
import json
import uuid as uuid_mod
from urllib.parse import unquote
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view as require_http_methods
from rest_framework.response import Response

from .authentication import _NodeUser
from .models import Author, Entry, Follow, FollowRequest, Comment, Like, CommentLike, InboxItem, Node, are_friends
from .utils import (
    build_author_obj,
    build_comment_like_obj,
    build_comment_obj,
    build_entry_obj,
    build_like_obj,
    normalize_fqid,
)

User = get_user_model()


def _is_authenticated_node(request):
    """Return True if the request was authenticated via NodeBasicAuthentication."""
    return isinstance(getattr(request, "user", None), _NodeUser)


def _get_authenticated_node(request):
    """Return the Node instance if authenticated via node auth, else None."""
    if _is_authenticated_node(request):
        return request.auth
    return None


def JsonResponse(data, status=200, **kwargs):
    """
    Compatibility wrapper: keep existing view logic intact while returning
    DRF Response objects so endpoints render in the browsable API.
    """
    kwargs.pop("safe", None)
    return Response(data, status=status)




def _get_request_author(request):
    """Return Author for request.user if linked, else None."""
    if not getattr(request, "user", None) or not request.user.is_authenticated:
        return None
    return getattr(request.user, "author_profile", None)


def _is_node_admin(request):
    """Return True when request.user is an authenticated node admin (staff)."""
    return bool(getattr(request, "user", None) and request.user.is_authenticated and request.user.is_staff)


def _normalize_incoming_fqid(fqid):
    """Decode and normalize a FQID captured from a request path or payload."""
    return normalize_fqid(unquote(str(fqid or "")))


def _candidate_local_api_bases(request=None, author=None):
    """Return canonical API bases that may represent this local node."""
    bases = set()
    if request is not None:
        bases.add(normalize_fqid(request.build_absolute_uri("/api/")))
    if author is not None and not author.remote_fqid and author.host:
        host = normalize_fqid(author.host)
        if host:
            if host.endswith("/api"):
                bases.add(host)
            else:
                bases.add(f"{host}/api")
    return {base for base in bases if base}


def _matches_local_author_fqid(fqid, author, request=None):
    normalized = _normalize_incoming_fqid(fqid)
    if not normalized or author.remote_fqid:
        return False
    return any(normalized == f"{api_base}/authors/{author.id}" for api_base in _candidate_local_api_bases(request, author))


def _matches_local_entry_fqid(fqid, entry, request=None):
    normalized = _normalize_incoming_fqid(fqid)
    if not normalized or entry.remote_fqid:
        return False
    return any(
        normalized == f"{api_base}/authors/{entry.author.id}/entries/{entry.id}"
        for api_base in _candidate_local_api_bases(request, entry.author)
    )


def _matches_local_comment_fqid(fqid, comment, request=None):
    normalized = _normalize_incoming_fqid(fqid)
    if not normalized or comment.remote_fqid:
        return False
    for api_base in _candidate_local_api_bases(request, comment.author):
        if normalized == f"{api_base}/authors/{comment.author.id}/commented/{comment.id}":
            return True
        if normalized == f"{api_base}/authors/{comment.entry.author.id}/entries/{comment.entry.id}/comments/{comment.id}":
            return True
    return False


def _matches_local_like_fqid(fqid, like, request=None):
    normalized = _normalize_incoming_fqid(fqid)
    if not normalized or like.remote_fqid:
        return False
    return any(normalized == f"{api_base}/authors/{like.author.id}/liked/{like.id}" for api_base in _candidate_local_api_bases(request, like.author))


def _author_can_edit(request, author):
    """
    US 2.12: True iff the request is from the author (authenticated as that author).
    Enforces: other authors cannot modify my entries—prevents impersonation.
    """
    req_author = _get_request_author(request)
    return req_author is not None and req_author.pk == author.pk


def _reject_non_author_modification(request, author, action="edit"):
    """
    US 2.12: Return 403 JsonResponse when a non-author tries to modify an author's content.
    action: 'create' | 'edit' | 'delete' — used for error message.
    """
    if _author_can_edit(request, author):
        return None
    if action == "create":
        msg = "Only the author can create entries for their profile. Other authors cannot modify your entries."
    else:
        msg = f"Only the entry's author can {action} it. Other authors cannot modify your entries."
    return JsonResponse({"detail": msg}, status=403)


def _inbox_entry_ids_for_recipient(recipient, remote_author=None):
    """Return entry IDs delivered to a recipient via inbox, optionally scoped to one author."""
    if recipient is None:
        return Entry.objects.none().values_list("id", flat=True)
    qs = InboxItem.objects.filter(recipient=recipient, entry__isnull=False)
    if remote_author is not None:
        qs = qs.filter(entry__author=remote_author)
    return qs.values_list("entry_id", flat=True)


def _payload_actor_id(body):
    actor_obj = body.get("author") or body.get("actor") or {}
    return actor_obj.get("id", "") if isinstance(actor_obj, dict) else ""


def _build_inbox_item_id(body):
    """Build a stable dedupe key for an inbox payload."""
    item_type = str(body.get("type", "")).lower().strip()
    explicit_id = _normalize_incoming_fqid(body.get("id", ""))
    if explicit_id:
        return explicit_id

    if item_type == "follow":
        actor_id = _normalize_incoming_fqid(_payload_actor_id(body))
        object_obj = body.get("object", {})
        object_id = object_obj.get("id", "") if isinstance(object_obj, dict) else ""
        object_id = _normalize_incoming_fqid(object_id)
        accepted = "1" if body.get("accepted") is True else "0"
        return f"follow:{actor_id}->{object_id}:accepted={accepted}"

    if item_type == "like":
        actor_id = _normalize_incoming_fqid(_payload_actor_id(body))
        object_id = _normalize_incoming_fqid(body.get("object", ""))
        if actor_id or object_id:
            return f"like:{actor_id}:{object_id}"

    if item_type == "comment":
        actor_id = _normalize_incoming_fqid(_payload_actor_id(body))
        entry_id = _normalize_incoming_fqid(body.get("entry", ""))
        comment_text = str(body.get("comment", "")).strip()
        seed = {"actor": actor_id, "entry": entry_id, "comment": comment_text}
        if actor_id or entry_id or comment_text:
            digest = hashlib.sha256(json.dumps(seed, sort_keys=True).encode("utf-8")).hexdigest()
            return f"comment:{digest}"

    if body:
        digest = hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode("utf-8")).hexdigest()
        return f"{item_type}:{digest}" if item_type else digest
    return ""


def _record_inbox_item(
    recipient,
    body,
    *,
    sender=None,
    entry=None,
    comment=None,
    like=None,
    comment_like=None,
    follow_request=None,
):
    """Persist a recipient-specific record of an inbox delivery."""
    item_type = str(body.get("type", "")).lower().strip()
    if item_type not in {
        InboxItem.TYPE_ENTRY,
        InboxItem.TYPE_COMMENT,
        InboxItem.TYPE_FOLLOW,
        InboxItem.TYPE_LIKE,
    }:
        return None

    item_id = _build_inbox_item_id(body)
    defaults = {
        "sender": sender,
        "summary": str(body.get("summary", "")).strip(),
        "raw_payload": body,
        "entry": entry,
        "comment": comment,
        "like": like,
        "comment_like": comment_like,
        "follow_request": follow_request,
    }
    if item_id:
        item, _ = InboxItem.objects.update_or_create(
            recipient=recipient,
            item_type=item_type,
            item_id=item_id,
            defaults=defaults,
        )
        return item
    return InboxItem.objects.create(
        recipient=recipient,
        item_type=item_type,
        item_id="",
        **defaults,
    )


# ----- Authors -----


@require_http_methods(["GET"])
def authors_list(request):
    """GET [local, remote]: retrieve all profiles (paginated). User stories: identity, multiple authors."""
    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    qs = Author.objects.filter(remote_fqid="").order_by("displayName")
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
    """
    GET: entries (public only if not auth as author; + friends-only for friends).
    POST: create entry (auth as author).
    """
    author = get_object_or_404(Author, id=author_serial)
    if request.method == "GET":
        qs = Entry.objects.filter(author=author).exclude(
            visibility=Entry.VISIBILITY_DELETED,
        ).order_by("-published")
        req_author = _get_request_author(request)
        if author.is_remote:
            if req_author is None:
                qs = qs.filter(visibility=Entry.VISIBILITY_PUBLIC)
            else:
                inbox_entry_ids = _inbox_entry_ids_for_recipient(req_author, remote_author=author)
                qs = qs.filter(
                    Q(visibility=Entry.VISIBILITY_PUBLIC)
                    | Q(visibility__in=[Entry.VISIBILITY_UNLISTED, Entry.VISIBILITY_FRIENDS], id__in=inbox_entry_ids)
                )
        elif req_author is None or req_author.pk != author.pk:
            is_follower = req_author and Follow.objects.filter(
                follower=req_author, following=author
            ).exists()
            if req_author and are_friends(req_author, author):
                qs = qs.filter(visibility__in=[
                    Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED, Entry.VISIBILITY_FRIENDS,
                ])
            elif is_follower:
                qs = qs.filter(visibility__in=[Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED])
            else:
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
        rejection = _reject_non_author_modification(request, author, "create")
        if rejection:
            return rejection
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
        # US 2.2: distribute entry to remote followers/friends
        from .remote import send_entry_to_followers
        send_entry_to_followers(entry, request)
        return JsonResponse(build_entry_obj(entry, request), status=201)


@require_http_methods(["GET", "PUT", "DELETE"])
def author_entry_detail(request, author_serial, entry_serial):
    """
    GET: single entry. PUT: update entry (auth as author).
    DELETE: soft-delete entry (US 2.9, auth as author).
    """
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)
    if request.method == "GET":
        req_author = _get_request_author(request)
        is_author = req_author is not None and req_author.pk == author.pk
        is_admin = _is_node_admin(request)
        if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)
        if (
            entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED)
            and not is_author
            and not is_admin
        ):
            if entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, author):
                pass
            else:
                return JsonResponse({"detail": "Not found or not allowed"}, status=404)
        return JsonResponse(build_entry_obj(entry, request, include_comments_likes=True))
    if request.method == "PUT":
        rejection = _reject_non_author_modification(request, author, "edit")
        if rejection:
            return rejection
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
        # US 2.4: re-send edited entry to remote followers/friends
        from .remote import send_entry_to_followers
        send_entry_to_followers(entry, request)
        return JsonResponse(build_entry_obj(entry, request, include_comments_likes=True))
    if request.method == "DELETE":
        rejection = _reject_non_author_modification(request, author, "delete")
        if rejection:
            return rejection
        if entry.visibility == Entry.VISIBILITY_DELETED:
            return JsonResponse({"detail": "Entry already deleted."}, status=404)
        original_visibility = entry.visibility
        entry.visibility = Entry.VISIBILITY_DELETED
        entry.save()
        # US 2.10: re-send deleted entry to remote inboxes
        from .remote import send_deleted_entry_to_followers
        send_deleted_entry_to_followers(entry, request, original_visibility)
        return JsonResponse({"detail": "Entry deleted."}, status=200)


@require_http_methods(["GET"])
def entry_image(request, author_serial, entry_serial):
    """GET: image entry as binary. Return 404 if not an image or deleted. User story #14, US 2.9."""
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)
    is_admin = _is_node_admin(request)
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if not _author_can_edit(request, author) and not is_admin and entry.visibility not in (
        Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED,
    ):
        req_author = _get_request_author(request)
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, author)):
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


# ----- Stream (US 3.1) -----


@require_http_methods(["GET"])
def stream(request):
    """
    GET [local]: personal stream for the authenticated author.

    US 3.1(i):   All PUBLIC entries the node knows about.
    US 3.1(ii):  UNLISTED entries from followed authors + FRIENDS entries from friends.
    US 3.1(iii): Always returns the most recent version (reads from DB).
    US 3.1(iv):  DELETED entries are explicitly excluded.
    US 3.2:      Sorted most recent first.
    """
    req_author = _get_request_author(request)
    if req_author is None:
        return JsonResponse({"detail": "Authentication required."}, status=403)

    following_ids = Follow.objects.filter(
        follower=req_author
    ).values_list("following_id", flat=True)
    friend_ids = Follow.objects.filter(
        follower_id__in=following_ids,
        following=req_author,
    ).values_list("follower_id", flat=True)
    remote_entry_ids = _inbox_entry_ids_for_recipient(req_author)
    unfollowed_ids = FollowRequest.objects.filter(
        actor=req_author, status=FollowRequest.STATUS_UNFOLLOWED
    ).values_list("object_id", flat=True)
    qs = Entry.objects.exclude(
        visibility=Entry.VISIBILITY_DELETED,
    ).exclude(
        author_id__in=unfollowed_ids,
    ).filter(
        Q(author__remote_fqid="", visibility=Entry.VISIBILITY_PUBLIC)
        | Q(author__remote_fqid="", visibility=Entry.VISIBILITY_UNLISTED, author_id__in=following_ids)
        | Q(author__remote_fqid="", visibility=Entry.VISIBILITY_FRIENDS, author_id__in=friend_ids)
        | Q(author__remote_fqid__gt="", visibility=Entry.VISIBILITY_PUBLIC)
        | Q(author__remote_fqid__gt="", visibility__in=[Entry.VISIBILITY_UNLISTED, Entry.VISIBILITY_FRIENDS], id__in=remote_entry_ids)
    ).select_related("author").order_by("-published")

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


# ----- Helpers for FQID-based lookups -----


def _extract_author_serial_from_fqid(fqid):
    """
    Extract the author UUID from a fully-qualified ID like
    http://host/api/authors/<uuid>/ — returns the last path segment.
    """
    stripped = _normalize_incoming_fqid(fqid)
    return stripped.rsplit("/", 1)[-1]


def _extract_serial_from_fqid(fqid):
    """Extract the last path segment (UUID) from a FQID."""
    decoded = _normalize_incoming_fqid(fqid)
    return decoded.rsplit("/", 1)[-1]


def _resolve_local_author_from_fqid(fqid, request=None):
    """Return local Author for the given FQID, or None."""
    from django.core.exceptions import ValidationError
    serial = _extract_author_serial_from_fqid(fqid)
    try:
        author = Author.objects.get(id=serial, remote_fqid="")
    except (Author.DoesNotExist, ValueError, ValidationError):
        return None
    return author if _matches_local_author_fqid(fqid, author, request) else None


def _resolve_author_from_fqid(fqid, request=None):
    """Resolve a local or remote author from their canonical FQID."""
    normalized = _normalize_incoming_fqid(fqid)
    if not normalized:
        return None
    remote = Author.objects.filter(remote_fqid=normalized).first()
    if remote is not None:
        return remote
    return _resolve_local_author_from_fqid(normalized, request=request)


def _extract_entry_author_fqid(entry_fqid):
    normalized = _normalize_incoming_fqid(entry_fqid)
    marker = "/entries/"
    if marker not in normalized:
        return ""
    return normalized.split(marker, 1)[0]


def _extract_comment_author_fqid(comment_fqid):
    normalized = _normalize_incoming_fqid(comment_fqid)
    marker = "/commented/"
    if marker not in normalized:
        return ""
    return normalized.split(marker, 1)[0]


def _extract_comment_entry_fqid(comment_fqid):
    normalized = _normalize_incoming_fqid(comment_fqid)
    marker = "/comments/"
    if marker not in normalized:
        return ""
    return normalized.split(marker, 1)[0]


def _extract_like_author_fqid(like_fqid):
    normalized = _normalize_incoming_fqid(like_fqid)
    marker = "/liked/"
    if marker not in normalized:
        return ""
    return normalized.split(marker, 1)[0]


def _resolve_entry_from_fqid(entry_fqid, request=None):
    """Resolve an entry by exact remote FQID first, then by local author/id pair."""
    normalized = _normalize_incoming_fqid(entry_fqid)
    if not normalized:
        return None

    entry = Entry.objects.select_related("author").filter(remote_fqid=normalized).first()
    if entry is not None:
        return entry

    serial = _extract_serial_from_fqid(normalized)
    author_fqid = _extract_entry_author_fqid(normalized)
    try:
        author = _resolve_author_from_fqid(author_fqid, request=request) if author_fqid else None
        if author is not None:
            entry = Entry.objects.select_related("author").filter(
                id=serial,
                author=author,
                remote_fqid__isnull=True,
            ).first()
            if entry is not None and _matches_local_entry_fqid(normalized, entry, request):
                return entry

        entry = Entry.objects.select_related("author").filter(id=serial, remote_fqid__isnull=True).first()
        return entry if entry is not None and _matches_local_entry_fqid(normalized, entry, request) else None
    except (ValueError, ValidationError):
        return None


def _resolve_comment_from_fqid(comment_fqid, request=None):
    """Resolve a comment by exact remote FQID first, then by its local canonical URL."""
    normalized = _normalize_incoming_fqid(comment_fqid)
    if not normalized:
        return None

    comment = Comment.objects.select_related("author", "entry", "entry__author").filter(
        remote_fqid=normalized,
    ).first()
    if comment is not None:
        return comment

    serial = _extract_serial_from_fqid(normalized)
    try:
        author_fqid = _extract_comment_author_fqid(normalized)
        if author_fqid:
            author = _resolve_author_from_fqid(author_fqid, request=request)
            if author is not None:
                comment = Comment.objects.select_related("author", "entry", "entry__author").filter(
                    id=serial,
                    author=author,
                    remote_fqid__isnull=True,
                ).first()
                if comment is not None and _matches_local_comment_fqid(normalized, comment, request):
                    return comment

        entry_fqid = _extract_comment_entry_fqid(normalized)
        if entry_fqid:
            entry = _resolve_entry_from_fqid(entry_fqid, request=request)
            if entry is not None:
                comment = Comment.objects.select_related("author", "entry", "entry__author").filter(
                    id=serial,
                    entry=entry,
                    remote_fqid__isnull=True,
                ).first()
                if comment is not None and _matches_local_comment_fqid(normalized, comment, request):
                    return comment

        comment = Comment.objects.select_related("author", "entry", "entry__author").filter(
            id=serial,
            remote_fqid__isnull=True,
        ).first()
        if comment is None:
            return None
        if normalized == serial or _matches_local_comment_fqid(normalized, comment, request):
            return comment
    except (ValueError, ValidationError):
        return None
    return None


def _resolve_like_from_fqid(like_fqid, request=None):
    """Resolve an entry-like or comment-like by exact FQID or local author/id pair."""
    normalized = _normalize_incoming_fqid(like_fqid)
    if not normalized:
        return None

    like = Like.objects.select_related("author", "entry", "entry__author").filter(
        remote_fqid=normalized,
    ).first()
    if like is not None:
        return like

    clike = CommentLike.objects.select_related(
        "author", "comment", "comment__entry", "comment__entry__author",
    ).filter(remote_fqid=normalized).first()
    if clike is not None:
        return clike

    serial = _extract_serial_from_fqid(normalized)
    author_fqid = _extract_like_author_fqid(normalized)
    try:
        author = _resolve_author_from_fqid(author_fqid, request=request) if author_fqid else None
        if author is not None:
            like = Like.objects.select_related("author", "entry", "entry__author").filter(
                id=serial,
                author=author,
                remote_fqid__isnull=True,
            ).first()
            if like is not None and _matches_local_like_fqid(normalized, like, request):
                return like
            clike = CommentLike.objects.select_related(
                "author", "comment", "comment__entry", "comment__entry__author",
            ).filter(
                id=serial,
                author=author,
                remote_fqid__isnull=True,
            ).first()
            if clike is not None and _matches_local_like_fqid(normalized, clike, request):
                return clike
            return None

        like = Like.objects.select_related("author", "entry", "entry__author").filter(
            id=serial,
            remote_fqid__isnull=True,
        ).first()
        if like is not None and _matches_local_like_fqid(normalized, like, request):
            return like
        clike = CommentLike.objects.select_related(
            "author", "comment", "comment__entry", "comment__entry__author",
        ).filter(
            id=serial,
            remote_fqid__isnull=True,
        ).first()
        if clike is not None and _matches_local_like_fqid(normalized, clike, request):
            return clike
        return None
    except (ValueError, ValidationError):
        return None


# ----- Following (US 6.1) -----


@require_http_methods(["GET"])
def following_list(request, author_serial):
    """GET: list of authors that author_serial is following (paginated)."""
    author = get_object_or_404(Author, id=author_serial)
    follows = Follow.objects.filter(follower=author).select_related("following")
    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    paginator = Paginator(follows, size)
    page = paginator.get_page(page_num)
    authors = [build_author_obj(f.following, request) for f in page.object_list]
    return JsonResponse({
        "type": "following",
        "following": authors,
        "page_number": page_num,
        "size": size,
        "count": paginator.count,
    })


@require_http_methods(["GET", "PUT", "DELETE"])
def following_detail(request, author_serial, foreign_author_id):
    """
    GET: check if author_serial follows foreign_author_id (200/404).
    PUT: author_serial wants to follow foreign_author_id (creates follow).
    DELETE: unfollow.

    US 6.2: Also resolves remote authors by their FQID.
    """
    author = get_object_or_404(Author, id=author_serial)
    target = _resolve_author_from_fqid(foreign_author_id, request=request)
    if target is None:
        return JsonResponse({"detail": "Author not found."}, status=404)

    if request.method == "GET":
        exists = Follow.objects.filter(follower=author, following=target).exists()
        if not exists:
            return JsonResponse({"detail": "Not following."}, status=404)
        return JsonResponse(build_author_obj(target, request))

    if request.method == "PUT":
        if not _author_can_edit(request, author):
            return JsonResponse({"detail": "Authentication required."}, status=403)
        if author.pk == target.pk:
            return JsonResponse({"detail": "Cannot follow yourself."}, status=400)
        if Follow.objects.filter(follower=author, following=target).exists():
            return JsonResponse({
                "type": "follow",
                "summary": f"{author.displayName} already follows {target.displayName}",
                "actor": build_author_obj(author, request),
                "object": build_author_obj(target, request),
            }, status=200)
        fr, created = FollowRequest.objects.get_or_create(
            actor=author, object=target,
            defaults={"status": FollowRequest.STATUS_PENDING},
        )
        if not created and fr.status in [FollowRequest.STATUS_DENIED, FollowRequest.STATUS_UNFOLLOWED]:
            fr.status = FollowRequest.STATUS_PENDING
            fr.save()

        if target.is_remote:
            from .remote import send_follow_to_remote_inbox
            send_follow_to_remote_inbox(author, target, request)

        return JsonResponse({
            "type": "follow",
            "summary": f"{author.displayName} wants to follow {target.displayName}",
            "actor": build_author_obj(author, request),
            "object": build_author_obj(target, request),
        }, status=200)

    if request.method == "DELETE":
        if not _author_can_edit(request, author):
            return JsonResponse({"detail": "Authentication required."}, status=403)
        Follow.objects.filter(follower=author, following=target).delete()
        FollowRequest.objects.filter(actor=author, object=target).update(status=FollowRequest.STATUS_UNFOLLOWED)
        return JsonResponse({"detail": "Unfollowed."}, status=200)


# ----- Followers (US 6.1) -----


@require_http_methods(["GET"])
def followers_list(request, author_serial):
    """GET: list of authors who follow author_serial (paginated)."""
    author = get_object_or_404(Author, id=author_serial)
    follows = Follow.objects.filter(following=author).select_related("follower")
    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    paginator = Paginator(follows, size)
    page = paginator.get_page(page_num)
    authors = [build_author_obj(f.follower, request) for f in page.object_list]
    return JsonResponse({
        "type": "followers",
        "followers": authors,
        "page_number": page_num,
        "size": size,
        "count": paginator.count,
    })


@require_http_methods(["GET", "PUT", "DELETE"])
def follower_detail(request, author_serial, foreign_author_id):
    """
    GET: check if foreign_author_id is a follower of author_serial (200/404).
    PUT: accept a pending follow request from foreign_author_id (US 6.3).
    DELETE: deny request / remove follower (auth required as author_serial).

    US 6.2: Also resolves remote authors by their FQID.
    """
    author = get_object_or_404(Author, id=author_serial)
    other = _resolve_author_from_fqid(foreign_author_id, request=request)
    if other is None:
        return JsonResponse({"detail": "Author not found."}, status=404)

    if request.method == "GET":
        exists = Follow.objects.filter(follower=other, following=author).exists()
        if not exists:
            return JsonResponse({"detail": "Not a follower."}, status=404)
        return JsonResponse(build_author_obj(other, request))

    if request.method == "PUT":
        if not _author_can_edit(request, author):
            return JsonResponse({"detail": "Authentication required."}, status=403)
        try:
            fr = FollowRequest.objects.get(
                actor=other, object=author, status=FollowRequest.STATUS_PENDING,
            )
        except FollowRequest.DoesNotExist:
            return JsonResponse({"detail": "No pending follow request."}, status=404)
        fr.status = FollowRequest.STATUS_ACCEPTED
        fr.save()
        Follow.objects.get_or_create(follower=other, following=author)
        if other.is_remote:
            from .remote import send_follow_acceptance_to_remote
            send_follow_acceptance_to_remote(author, other, request)
        return JsonResponse(build_author_obj(other, request))

    if request.method == "DELETE":
        if not _author_can_edit(request, author):
            return JsonResponse({"detail": "Authentication required."}, status=403)
        fr = FollowRequest.objects.filter(actor=other, object=author).first()
        if fr and fr.status == FollowRequest.STATUS_PENDING:
            fr.status = FollowRequest.STATUS_DENIED
            fr.save()
        Follow.objects.filter(follower=other, following=author).delete()
        return JsonResponse({"detail": "Follower removed / request denied."}, status=200)


# ----- Friends (US 6.8) -----


@require_http_methods(["GET"])
def friends_list(request, author_serial):
    """GET: list of friends (mutual followers) for author_serial (paginated)."""
    author = get_object_or_404(Author, id=author_serial)
    following_ids = Follow.objects.filter(
        follower=author
    ).values_list("following_id", flat=True)
    mutual = Follow.objects.filter(
        following=author, follower_id__in=following_ids,
    ).select_related("follower")
    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    paginator = Paginator(mutual, size)
    page = paginator.get_page(page_num)
    authors = [build_author_obj(f.follower, request) for f in page.object_list]
    return JsonResponse({
        "type": "friends",
        "friends": authors,
        "page_number": page_num,
        "size": size,
        "count": paginator.count,
    })


@require_http_methods(["GET"])
def friend_detail(request, author_serial, foreign_author_id):
    """GET: check if foreign_author_id is a friend of author_serial (200/404)."""
    author = get_object_or_404(Author, id=author_serial)
    other = _resolve_author_from_fqid(foreign_author_id, request=request)
    if other is None:
        return JsonResponse({"detail": "Author not found."}, status=404)
    if not are_friends(author, other):
        return JsonResponse({"detail": "Not friends."}, status=404)
    return JsonResponse(build_author_obj(other, request))


# ----- Follow requests -----

@require_http_methods(["GET"])
def follow_requests_list(request, author_serial):
    """
    GET: list of pending follow requests for author_serial (US 6.3).
    Only the target author (authenticated) can see their pending requests.
    """
    author = get_object_or_404(Author, id=author_serial)
    if not _author_can_edit(request, author):
        return JsonResponse({"detail": "Authentication required."}, status=403)
    pending = FollowRequest.objects.filter(
        object=author, status=FollowRequest.STATUS_PENDING,
    ).select_related("actor")
    items = []
    for fr in pending:
        items.append({
            "type": "follow",
            "summary": f"{fr.actor.displayName} wants to follow {author.displayName}",
            "actor": build_author_obj(fr.actor, request),
            "object": build_author_obj(author, request),
        })
    return JsonResponse({
        "type": "follow_requests",
        "items": items,
    })


@require_http_methods(["GET", "POST"])
def inbox_post(request, author_serial):
    """
    POST: receive a follow / like / comment / entry object in the author's inbox.
    GET: list inbox items (placeholder — returns empty for now).

    US 8.5: RESTful interface for inter-node and alternate-client operations.
    US 8.8: Reject requests from nodes without valid credentials.
    """
    author = get_object_or_404(Author, id=author_serial)

    if request.method == "GET":
        if not _author_can_edit(request, author) and not _is_node_admin(request):
            return JsonResponse({"detail": "Authentication required."}, status=403)
        return JsonResponse({
            "type": "inbox",
            "author": build_author_obj(author, request),
            "items": list(author.inbox_items.order_by("-received").values_list("raw_payload", flat=True)),
        })

    # US 8.8: POST requires either a logged-in local user, staff, or valid node auth.
    is_local_user = (
        getattr(request, "user", None)
        and hasattr(request.user, "is_authenticated")
        and request.user.is_authenticated
        and not _is_authenticated_node(request)
    )
    if not is_local_user and not _is_authenticated_node(request):
        return JsonResponse(
            {"detail": "Authentication required. Provide valid HTTP Basic Auth node credentials."},
            status=401,
        )

    try:
        body = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON"}, status=400)

    obj_type = str(body.get("type", "")).lower()

    if obj_type == "follow":
        is_acceptance = body.get("accepted", False) is True

        if is_acceptance:
            object_obj = body.get("object", {})
            object_fqid = object_obj.get("id", "") if isinstance(object_obj, dict) else ""
            target = _resolve_author_from_fqid(object_fqid, request=request)
            if target is None and isinstance(object_obj, dict) and object_obj.get("id"):
                from .remote import get_or_create_remote_author
                target = get_or_create_remote_author(object_obj)
            if target is None:
                return JsonResponse({"detail": "Object author not found."}, status=404)

            fr = FollowRequest.objects.filter(
                actor=author, object=target, status=FollowRequest.STATUS_PENDING,
            ).first()
            if fr:
                fr.status = FollowRequest.STATUS_ACCEPTED
                fr.save()
                Follow.objects.get_or_create(follower=author, following=target)
            elif not Follow.objects.filter(follower=author, following=target).exists():
                FollowRequest.objects.update_or_create(
                    actor=author, object=target,
                    defaults={"status": FollowRequest.STATUS_ACCEPTED},
                )
                Follow.objects.get_or_create(follower=author, following=target)
                fr = FollowRequest.objects.filter(actor=author, object=target).first()

            _record_inbox_item(
                author,
                body,
                sender=target,
                follow_request=fr,
            )

            # US 6.6: If mutual (friends), sync historical friends-only posts
            from .models import are_friends
            if are_friends(author, target):
                if target.is_remote:
                    from .remote import sync_remote_friend_posts, push_historical_friends_posts
                    sync_remote_friend_posts(target, request)
                    push_historical_friends_posts(author, target, request)

            return JsonResponse({
                "type": "follow",
                "summary": f"{target.displayName} accepted {author.displayName}'s follow request",
                "actor": build_author_obj(author, request),
                "object": build_author_obj(target, request),
            }, status=200)

        actor_obj = body.get("actor", {})
        actor_id = actor_obj.get("id", "") if isinstance(actor_obj, dict) else ""
        actor = _resolve_author_from_fqid(actor_id, request=request)
        if actor is None or (actor is not None and actor.is_remote):
            from .remote import get_or_create_remote_author
            if isinstance(actor_obj, dict) and actor_obj.get("id"):
                actor = get_or_create_remote_author(actor_obj)
        if actor is None:
            return JsonResponse({"detail": "Actor author not found."}, status=404)
        if actor.pk == author.pk:
            return JsonResponse({"detail": "Cannot follow yourself."}, status=400)
        fr, created = FollowRequest.objects.get_or_create(
            actor=actor, object=author,
            defaults={"status": FollowRequest.STATUS_PENDING},
        )
        if not created and fr.status == FollowRequest.STATUS_DENIED:
            fr.status = FollowRequest.STATUS_PENDING
            fr.save()
        if not created and fr.status == FollowRequest.STATUS_ACCEPTED:
            already_following = Follow.objects.filter(follower=actor, following=author).exists()
            if actor.is_remote and already_following:
                from .remote import send_follow_acceptance_to_remote
                send_follow_acceptance_to_remote(author, actor, request)
            _record_inbox_item(
                author,
                body,
                sender=actor,
                follow_request=fr,
            )
            return JsonResponse({
                "type": "follow",
                "summary": f"{author.displayName} already accepted {actor.displayName}'s follow request",
                "actor": build_author_obj(actor, request),
                "object": build_author_obj(author, request),
                "accepted": True,
            }, status=200)
        _record_inbox_item(
            author,
            body,
            sender=actor,
            follow_request=fr,
        )
        return JsonResponse({
            "type": "follow",
            "summary": f"{actor.displayName} wants to follow {author.displayName}",
            "actor": build_author_obj(actor, request),
            "object": build_author_obj(author, request),
        }, status=201)

    if obj_type == "like":
        actor_obj = body.get("author") or body.get("actor") or {}
        actor_id = actor_obj.get("id", "") if isinstance(actor_obj, dict) else ""
        actor = _resolve_author_from_fqid(actor_id, request=request)
        if actor is None:
            from .remote import get_or_create_remote_author
            if isinstance(actor_obj, dict) and actor_obj.get("id"):
                actor = get_or_create_remote_author(actor_obj)
        if actor is None:
            return JsonResponse({"detail": "Author not found."}, status=404)
        object_url = body.get("object", "")
        remote_like_fqid = _normalize_incoming_fqid(body.get("id", ""))

        comment = _resolve_comment_from_fqid(object_url, request=request)
        if comment is not None:
            clike = CommentLike.objects.filter(remote_fqid=remote_like_fqid).first() if remote_like_fqid else None
            created = False
            if clike is None:
                clike, created = CommentLike.objects.get_or_create(
                    author=actor,
                    comment=comment,
                    defaults={"remote_fqid": remote_like_fqid or None},
                )
            elif remote_like_fqid and clike.remote_fqid != remote_like_fqid:
                clike.remote_fqid = remote_like_fqid
                clike.save(update_fields=["remote_fqid"])
            _record_inbox_item(
                author,
                body,
                sender=actor,
                comment=comment,
                comment_like=clike,
            )
            if not comment.entry.author.is_remote:
                from .remote import send_comment_like_to_entry_audience
                send_comment_like_to_entry_audience(clike, request, exclude_author=actor)
            return JsonResponse(build_comment_like_obj(clike, request), status=201 if created else 200)

        entry = _resolve_entry_from_fqid(object_url, request=request)
        if entry is None:
            return JsonResponse({"detail": "Entry or comment not found."}, status=404)

        like = Like.objects.filter(remote_fqid=remote_like_fqid).first() if remote_like_fqid else None
        created = False
        if like is None:
            like, created = Like.objects.get_or_create(
                author=actor,
                entry=entry,
                defaults={"remote_fqid": remote_like_fqid or None},
            )
        elif remote_like_fqid and like.remote_fqid != remote_like_fqid:
            like.remote_fqid = remote_like_fqid
            like.save(update_fields=["remote_fqid"])
        _record_inbox_item(
            author,
            body,
            sender=actor,
            entry=entry,
            like=like,
        )
        if not entry.author.is_remote:
            from .remote import send_like_to_entry_audience
            send_like_to_entry_audience(like, request, exclude_author=actor)
        return JsonResponse(build_like_obj(like, request), status=201 if created else 200)

    if obj_type == "comment":
        actor_obj = body.get("author", {})
        actor_id = actor_obj.get("id", "") if isinstance(actor_obj, dict) else ""
        actor = _resolve_author_from_fqid(actor_id, request=request)
        if actor is None:
            from .remote import get_or_create_remote_author
            if isinstance(actor_obj, dict) and actor_obj.get("id"):
                actor = get_or_create_remote_author(actor_obj)
        if actor is None:
            return JsonResponse({"detail": "Author not found."}, status=404)
        entry_url = body.get("entry", "")
        entry = _resolve_entry_from_fqid(entry_url, request=request)
        if entry is None:
            return JsonResponse({"detail": "Entry not found."}, status=404)
        text = str(body.get("comment", "")).strip()
        if not text:
            return JsonResponse({"detail": "Comment text required."}, status=400)
        content_type = str(body.get("contentType", Entry.CONTENT_PLAIN))[:50]
        remote_comment_fqid = _normalize_incoming_fqid(body.get("id", ""))
        comment = Comment.objects.filter(remote_fqid=remote_comment_fqid).first() if remote_comment_fqid else None
        created = False
        if comment is None:
            comment = Comment.objects.create(
                author=actor,
                entry=entry,
                comment=text,
                contentType=content_type,
                remote_fqid=remote_comment_fqid or None,
            )
            created = True
        else:
            comment.author = actor
            comment.entry = entry
            comment.comment = text
            comment.contentType = content_type
            comment.save(update_fields=["author", "entry", "comment", "contentType"])
        _record_inbox_item(
            author,
            body,
            sender=actor,
            entry=entry,
            comment=comment,
        )
        if not entry.author.is_remote:
            from .remote import send_comment_to_entry_audience
            send_comment_to_entry_audience(comment, request, exclude_author=actor)
        return JsonResponse(build_comment_obj(comment, request), status=201 if created else 200)

    if obj_type == "entry":
        # US 2.2: store the incoming remote entry so the local author's
        # stream can display it.
        author_obj = body.get("author", {})
        if isinstance(author_obj, dict) and author_obj.get("id"):
            from .remote import get_or_create_remote_author
            remote_author = get_or_create_remote_author(author_obj)
        else:
            remote_author = None

        if remote_author is None:
            return JsonResponse({"detail": "Entry author not resolvable."}, status=400)

        # Extract entry fields from the incoming object
        entry_fqid = _normalize_incoming_fqid(body.get("id", ""))
        title = str(body.get("title", ""))[:255]
        description = str(body.get("description", ""))[:500]
        content = str(body.get("content", ""))
        content_type = str(body.get("contentType", Entry.CONTENT_PLAIN))[:50]
        visibility = str(body.get("visibility", Entry.VISIBILITY_PUBLIC))
        if visibility not in dict(Entry.VISIBILITY_CHOICES):
            visibility = Entry.VISIBILITY_PUBLIC

        # Prefer exact FQID matching for remote updates. Fallback to the
        # author/id pair when migrating older rows that predate remote_fqid.
        existing = Entry.objects.filter(remote_fqid=entry_fqid).first() if entry_fqid else None
        entry_serial = _extract_serial_from_fqid(entry_fqid) if entry_fqid else ""
        try:
            entry_uuid = uuid_mod.UUID(entry_serial)
        except (ValueError, AttributeError):
            entry_uuid = uuid_mod.uuid4()

        if existing is None:
            existing = Entry.objects.filter(id=entry_uuid, author=remote_author).first()
            if existing and not existing.remote_fqid and entry_fqid:
                existing.remote_fqid = entry_fqid

        if existing:
            existing.title = title
            existing.description = description
            existing.content = content
            existing.contentType = content_type
            existing.visibility = visibility
            if entry_fqid:
                existing.remote_fqid = entry_fqid
            existing.save()
            _record_inbox_item(
                author,
                body,
                sender=remote_author,
                entry=existing,
            )
            return JsonResponse({"detail": "Entry updated."}, status=200)

        entry = Entry.objects.create(
            id=entry_uuid,
            author=remote_author,
            title=title,
            description=description,
            content=content,
            contentType=content_type,
            visibility=visibility,
            remote_fqid=entry_fqid or None,
        )
        _record_inbox_item(
            author,
            body,
            sender=remote_author,
            entry=entry,
        )
        return JsonResponse({"detail": "Entry received."}, status=201)

    return JsonResponse({"detail": f"Unknown type: {obj_type}"}, status=400)


@require_http_methods(["GET", "POST"])
def entry_comments_list(request, author_serial, entry_serial):
    """
    GET [local, remote]: list comments on an entry.
    POST [local]: authenticated author adds a comment on an entry they can access.
    """
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)

    req_author = _get_request_author(request)
    is_author = req_author is not None and req_author.pk == author.pk
    is_admin = _is_node_admin(request)

    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, author)):
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)

    if request.method == "GET":
        page_num = max(1, int(request.GET.get("page", 1)))
        size = max(1, min(100, int(request.GET.get("size", 10))))
        comments_qs = Comment.objects.filter(entry=entry).select_related("author")
        if entry.visibility == Entry.VISIBILITY_FRIENDS and not is_admin:
            friend_ids = set(
                Follow.objects.filter(following=author, follower__in=
                    Follow.objects.filter(follower=author).values_list("following_id", flat=True)
                ).values_list("follower_id", flat=True)
            )
            viewer_is_friend = req_author and req_author.pk in friend_ids
            comments_qs = comments_qs.filter(
                Q(author__in=friend_ids) | Q(author=author)
                | (Q(author=req_author) if req_author else Q(pk__in=[]))
            ) if not (viewer_is_friend or is_author) else comments_qs
        paginator = Paginator(comments_qs, size)
        page = paginator.get_page(page_num)
        items = [build_comment_obj(c, request) for c in page.object_list]
        api_base = request.build_absolute_uri("/api/").rstrip("/")
        web_base = request.build_absolute_uri("/").rstrip("/")
        author_serial_str = str(author.id)
        entry_serial_str = str(entry.id)
        return JsonResponse({
            "type": "comments",
            "id": f"{api_base}/authors/{author_serial_str}/entries/{entry_serial_str}/comments",
            "web": f"{web_base}/authors/{author_serial_str}/entries/{entry_serial_str}/",
            "page_number": page_num,
            "size": size,
            "count": paginator.count,
            "src": items,
        })

    # POST: create a comment
    if not request.user.is_authenticated or req_author is None:
        return JsonResponse({"detail": "Authentication required."}, status=403)
    try:
        body = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON"}, status=400)
    text = str(body.get("comment", "")).strip()
    if not text:
        return JsonResponse({"detail": "Field 'comment' is required."}, status=400)
    content_type = str(body.get("contentType", Entry.CONTENT_PLAIN))[:50]
    comment = Comment.objects.create(
        author=req_author,
        entry=entry,
        comment=text,
        contentType=content_type,
    )
    if entry.author.is_remote:
        from .remote import send_comment_to_remote_inbox
        send_comment_to_remote_inbox(comment, request)
    else:
        from .remote import send_comment_to_entry_audience
        send_comment_to_entry_audience(comment, request)
    return JsonResponse(build_comment_obj(comment, request), status=201)


@require_http_methods(["GET"])
def entry_comment_detail(request, author_serial, entry_serial, comment_fqid):
    """
    GET [local, remote]: get a single comment object for an entry by comment FQID.
    For local comments we resolve the comment's UUID from the FQID.
    """
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)

    # Reuse the same visibility checks as list endpoint
    req_author = _get_request_author(request)
    is_author = req_author is not None and req_author.pk == author.pk
    is_admin = _is_node_admin(request)
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, author)):
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)

    comment = _resolve_comment_from_fqid(comment_fqid, request=request)
    if comment is None or comment.entry_id != entry.pk:
        return JsonResponse({"detail": "Not found."}, status=404)
    return JsonResponse(build_comment_obj(comment, request))


@require_http_methods(["GET"])
def comment_likes_list(request, author_serial, entry_serial, comment_fqid):
    """
    GET [local, remote]: list likes on a specific comment.
    """
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)

    # Reuse entry visibility rules
    req_author = _get_request_author(request)
    is_author = req_author is not None and req_author.pk == author.pk
    is_admin = _is_node_admin(request)
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, author)):
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)

    comment = _resolve_comment_from_fqid(comment_fqid, request=request)
    if comment is None or comment.entry_id != entry.pk:
        return JsonResponse({"detail": "Not found."}, status=404)

    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    likes_qs = CommentLike.objects.filter(comment=comment).select_related("author")
    paginator = Paginator(likes_qs, size)
    page = paginator.get_page(page_num)
    items = [build_comment_like_obj(like, request) for like in page.object_list]

    api_base = request.build_absolute_uri("/api/").rstrip("/")
    comment_base = (
        normalize_fqid(comment.remote_fqid)
        if comment.remote_fqid
        else f"{api_base}/authors/{author.id}/commented/{comment.id}"
    )
    return JsonResponse({
        "type": "likes",
        "id": f"{comment_base}/likes",
        "page_number": page_num,
        "size": size,
        "count": paginator.count,
        "src": items,
    })


@require_http_methods(["GET"])
def entry_likes_list(request, author_serial, entry_serial):
    """
    GET [local, remote]: list likes on an entry.
    """
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)

    req_author = _get_request_author(request)
    is_author = req_author is not None and req_author.pk == author.pk
    is_admin = _is_node_admin(request)

    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, author)):
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)

    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    likes_qs = Like.objects.filter(entry=entry).select_related("author")
    paginator = Paginator(likes_qs, size)
    page = paginator.get_page(page_num)
    items = [build_like_obj(like, request) for like in page.object_list]
    api_base = request.build_absolute_uri("/api/").rstrip("/")
    author_serial_str = str(author.id)
    entry_serial_str = str(entry.id)
    return JsonResponse({
        "type": "likes",
        "id": f"{api_base}/authors/{author_serial_str}/entries/{entry_serial_str}/likes",
        "page_number": page_num,
        "size": size,
        "count": paginator.count,
        "src": items,
    })


# ----- Commented (comments BY an author) -----


@require_http_methods(["GET", "POST"])
def commented_list(request, author_serial):
    """
    GET: paginated list of comments made by author_serial.
    POST [local]: create a comment object whose `entry` field is an entry FQID.
    """
    author = get_object_or_404(Author, id=author_serial)

    if request.method == "GET":
        qs = Comment.objects.filter(author=author).select_related("author", "entry", "entry__author")
        page_num = max(1, int(request.GET.get("page", 1)))
        size = max(1, min(100, int(request.GET.get("size", 10))))
        paginator = Paginator(qs, size)
        page = paginator.get_page(page_num)
        items = [build_comment_obj(c, request) for c in page.object_list]
        api_base = request.build_absolute_uri("/api/").rstrip("/")
        return JsonResponse({
            "type": "comments",
            "id": f"{api_base}/authors/{author_serial}/commented",
            "page_number": page_num,
            "size": size,
            "count": paginator.count,
            "src": items,
        })

    # POST: create a comment on the entry referenced by entry FQID
    req_author = _get_request_author(request)
    if not request.user.is_authenticated or req_author is None or req_author.pk != author.pk:
        return JsonResponse({"detail": "Authentication required."}, status=403)

    try:
        body = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        return JsonResponse({"detail": "Invalid JSON"}, status=400)

    if str(body.get("type", "")).lower() != "comment":
        return JsonResponse({"detail": "Invalid type for commented POST, expected 'comment'."}, status=400)

    entry_fqid = body.get("entry", "")
    if not entry_fqid:
        return JsonResponse({"detail": "Field 'entry' (FQID) is required."}, status=400)

    entry = _resolve_entry_from_fqid(entry_fqid, request=request)
    if entry is None:
        return JsonResponse({"detail": "Entry not found."}, status=404)

    text = str(body.get("comment", "")).strip()
    if not text:
        return JsonResponse({"detail": "Field 'comment' is required."}, status=400)
    content_type = str(body.get("contentType", Entry.CONTENT_PLAIN))[:50]

    # Reuse the same visibility rules as entry_comments_list (local viewpoint)
    target_author = entry.author
    req_viewer = req_author
    is_author = req_viewer is not None and req_viewer.pk == target_author.pk
    is_admin = _is_node_admin(request)
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_viewer and are_friends(req_viewer, target_author)):
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)

    comment = Comment.objects.create(
        author=req_author,
        entry=entry,
        comment=text,
        contentType=content_type,
    )
    if entry.author.is_remote:
        from .remote import send_comment_to_remote_inbox
        send_comment_to_remote_inbox(comment, request)
    else:
        from .remote import send_comment_to_entry_audience
        send_comment_to_entry_audience(comment, request)
    return JsonResponse(build_comment_obj(comment, request), status=201)


@require_http_methods(["GET"])
def commented_detail(request, author_serial, comment_serial):
    """GET: single comment made by author_serial."""
    author = get_object_or_404(Author, id=author_serial)
    try:
        comment = Comment.objects.select_related("author", "entry", "entry__author").get(
            id=comment_serial, author=author,
        )
    except (Comment.DoesNotExist, ValueError):
        return JsonResponse({"detail": "Not found."}, status=404)
    return JsonResponse(build_comment_obj(comment, request))


# ----- Liked (things an author has liked) -----


@require_http_methods(["GET"])
def liked_list(request, author_serial):
    """GET: paginated list of things author_serial has liked (entries + comments)."""
    author = get_object_or_404(Author, id=author_serial)

    entry_likes = Like.objects.filter(author=author).select_related(
        "author", "entry", "entry__author",
    )
    comment_likes = CommentLike.objects.filter(author=author).select_related(
        "author", "comment", "comment__entry", "comment__entry__author",
    )

    items = []
    for like in entry_likes:
        items.append({"published": like.published, "obj": build_like_obj(like, request)})
    for like in comment_likes:
        items.append({"published": like.published, "obj": build_comment_like_obj(like, request)})
    items.sort(key=lambda x: x["published"], reverse=True)

    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    start = (page_num - 1) * size
    end = start + size
    page_items = [i["obj"] for i in items[start:end]]

    api_base = request.build_absolute_uri("/api/").rstrip("/")
    return JsonResponse({
        "type": "likes",
        "id": f"{api_base}/authors/{author_serial}/liked",
        "page_number": page_num,
        "size": size,
        "count": len(items),
        "src": page_items,
    })


@require_http_methods(["GET"])
def liked_detail(request, author_serial, like_serial):
    """GET: single like by author_serial (could be entry-like or comment-like)."""
    author = get_object_or_404(Author, id=author_serial)
    try:
        like = Like.objects.select_related("author", "entry", "entry__author").get(
            id=like_serial, author=author,
        )
        return JsonResponse(build_like_obj(like, request))
    except (Like.DoesNotExist, ValueError):
        pass
    try:
        clike = CommentLike.objects.select_related(
            "author", "comment", "comment__entry", "comment__entry__author",
        ).get(id=like_serial, author=author)
        return JsonResponse(build_comment_like_obj(clike, request))
    except (CommentLike.DoesNotExist, ValueError):
        pass
    return JsonResponse({"detail": "Not found."}, status=404)


# ----- FQID-based lookups -----


@require_http_methods(["GET"])
def entry_by_fqid(request, entry_fqid):
    """GET: retrieve an entry by its fully-qualified ID."""
    entry = _resolve_entry_from_fqid(entry_fqid, request=request)
    if entry is None:
        return JsonResponse({"detail": "Not found."}, status=404)

    req_author = _get_request_author(request)
    is_author = req_author is not None and req_author.pk == entry.author.pk
    is_admin = _is_node_admin(request)
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found."}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, entry.author)):
            return JsonResponse({"detail": "Not found."}, status=404)
    return JsonResponse(build_entry_obj(entry, request, include_comments_likes=True))


@require_http_methods(["GET"])
def entry_image_by_fqid(request, entry_fqid):
    """GET: retrieve the image of an entry by its FQID."""
    entry = _resolve_entry_from_fqid(entry_fqid, request=request)
    if entry is None:
        return JsonResponse({"detail": "Not found."}, status=404)

    is_admin = _is_node_admin(request)
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found."}, status=404)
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


@require_http_methods(["GET"])
def entry_comments_by_fqid(request, entry_fqid):
    """GET: list comments on an entry looked up by FQID."""
    entry = _resolve_entry_from_fqid(entry_fqid, request=request)
    if entry is None:
        return JsonResponse({"detail": "Not found."}, status=404)

    req_author = _get_request_author(request)
    is_admin = _is_node_admin(request)
    is_author = req_author is not None and req_author.pk == entry.author.pk
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, entry.author)):
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)

    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    comments_qs = Comment.objects.filter(entry=entry).select_related("author")
    paginator = Paginator(comments_qs, size)
    page = paginator.get_page(page_num)
    items = [build_comment_obj(c, request) for c in page.object_list]
    comments_id = f"{normalize_fqid(entry.remote_fqid) if entry.remote_fqid else request.build_absolute_uri(f'/api/authors/{entry.author.id}/entries/{entry.id}/').rstrip('/')}/comments"
    return JsonResponse({
        "type": "comments",
        "id": comments_id,
        "page_number": page_num,
        "size": size,
        "count": paginator.count,
        "src": items,
    })


@require_http_methods(["GET"])
def entry_likes_by_fqid(request, entry_fqid):
    """GET: list likes on an entry looked up by FQID."""
    entry = _resolve_entry_from_fqid(entry_fqid, request=request)
    if entry is None:
        return JsonResponse({"detail": "Not found."}, status=404)

    req_author = _get_request_author(request)
    is_admin = _is_node_admin(request)
    is_author = req_author is not None and req_author.pk == entry.author.pk
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, entry.author)):
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)

    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(100, int(request.GET.get("size", 10))))
    likes_qs = Like.objects.filter(entry=entry).select_related("author")
    paginator = Paginator(likes_qs, size)
    page = paginator.get_page(page_num)
    items = [build_like_obj(like, request) for like in page.object_list]
    likes_id = f"{normalize_fqid(entry.remote_fqid) if entry.remote_fqid else request.build_absolute_uri(f'/api/authors/{entry.author.id}/entries/{entry.id}/').rstrip('/')}/likes"
    return JsonResponse({
        "type": "likes",
        "id": likes_id,
        "page_number": page_num,
        "size": size,
        "count": paginator.count,
        "src": items,
    })


@require_http_methods(["GET"])
def comment_by_fqid(request, comment_fqid):
    """GET: retrieve a single comment by its FQID."""
    comment = _resolve_comment_from_fqid(comment_fqid, request=request)
    if comment is None:
        return JsonResponse({"detail": "Not found."}, status=404)

    entry = comment.entry
    req_author = _get_request_author(request)
    is_admin = _is_node_admin(request)
    is_author = req_author is not None and req_author.pk == entry.author.pk
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, entry.author)):
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)

    return JsonResponse(build_comment_obj(comment, request))


@require_http_methods(["GET"])
def like_by_fqid(request, like_fqid):
    """GET: retrieve a single like by its FQID (entry-like or comment-like)."""
    like_obj = _resolve_like_from_fqid(like_fqid, request=request)
    if like_obj is None:
        return JsonResponse({"detail": "Not found."}, status=404)

    if isinstance(like_obj, Like):
        like = like_obj
        entry = like.entry
        req_author = _get_request_author(request)
        is_admin = _is_node_admin(request)
        is_author = req_author is not None and req_author.pk == entry.author.pk
        if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)
        if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
            if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, entry.author)):
                return JsonResponse({"detail": "Not found or not allowed"}, status=404)
        return JsonResponse(build_like_obj(like, request))

    clike = like_obj
    entry = clike.comment.entry
    req_author = _get_request_author(request)
    is_admin = _is_node_admin(request)
    is_author = req_author is not None and req_author.pk == entry.author.pk
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if not (entry.visibility == Entry.VISIBILITY_FRIENDS and req_author and are_friends(req_author, entry.author)):
            return JsonResponse({"detail": "Not found or not allowed"}, status=404)
    return JsonResponse(build_comment_like_obj(clike, request))
