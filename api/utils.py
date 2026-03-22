"""
Helpers for building spec-compliant API responses (author, entry objects).
"""

from django.utils import timezone

from .models import Comment, Follow, Like, CommentLike


def normalize_fqid(value):
    """Normalize a FQID for storage and exact comparison."""
    return str(value or "").strip().rstrip("/")


def _web_from_fqid(fqid):
    """Best-effort HTML URL derived from an API FQID."""
    normalized = normalize_fqid(fqid)
    if not normalized:
        return ""
    return normalized.replace("/api/", "/") + "/"


def build_entry_fqid(entry, request):
    """Return the canonical API id for an entry."""
    if entry.remote_fqid:
        return normalize_fqid(entry.remote_fqid)
    api_base = request.build_absolute_uri("/api/").rstrip("/")
    return f"{api_base}/authors/{entry.author.id}/entries/{entry.id}/"


def build_comment_fqid(comment, request):
    """Return the canonical API id for a comment."""
    if comment.remote_fqid:
        return normalize_fqid(comment.remote_fqid)
    api_base = request.build_absolute_uri("/api/").rstrip("/")
    return f"{api_base}/authors/{comment.author.id}/commented/{comment.id}"


def build_like_fqid(like, request):
    """Return the canonical API id for an entry-like or comment-like."""
    if like.remote_fqid:
        return normalize_fqid(like.remote_fqid)
    api_base = request.build_absolute_uri("/api/").rstrip("/")
    return f"{api_base}/authors/{like.author.id}/liked/{like.id}"


def build_author_obj(author, request):
    """Build author dict for API (id, host, displayName, github, profileImage, web)."""
    if author.remote_fqid:
        remote_fqid = normalize_fqid(author.remote_fqid)
        return {
            "type": "author",
            "id": remote_fqid,
            "host": author.host or "",
            "displayName": author.displayName or str(author.id),
            "github": author.github or "",
            "profileImage": author.profileImage or "",
            "web": _web_from_fqid(remote_fqid),
        }
    base = request.build_absolute_uri("/").rstrip("/")
    api_base = request.build_absolute_uri("/api/").rstrip("/")
    author_serial = str(author.id)
    author_id = f"{api_base}/authors/{author_serial}/"
    web = f"{base}/authors/{author_serial}/"
    return {
        "type": "author",
        "id": author_id,
        "host": api_base + "/",
        "displayName": author.displayName or author_serial,
        "github": author.github or "",
        "profileImage": author.profileImage or "",
        "web": web,
    }


def _get_friend_ids(author):
    """Return set of author PKs who are friends (mutual followers) of the given author."""
    following_ids = set(Follow.objects.filter(follower=author).values_list("following_id", flat=True))
    return set(
        Follow.objects.filter(following=author, follower_id__in=following_ids)
        .values_list("follower_id", flat=True)
    )


def build_entry_obj(entry, request, include_comments_likes=False):
    """Build entry dict for API. include_comments_likes=False for list/create/update."""
    author = entry.author
    author_serial = str(author.id)
    entry_serial = str(entry.id)
    entry_id = build_entry_fqid(entry, request)
    web_base = request.build_absolute_uri("/").rstrip("/")
    web = _web_from_fqid(entry.remote_fqid) if entry.remote_fqid else f"{web_base}/authors/{author_serial}/entries/{entry_serial}/"
    published = entry.published
    if timezone.is_naive(published):
        published = timezone.make_aware(published)
    published_str = published.strftime("%Y-%m-%dT%H:%M:%S+00:00")

    data = {
        "type": "entry",
        "id": entry_id,
        "web": web,
        "title": entry.title,
        "description": entry.description or "",
        "contentType": entry.contentType,
        "content": entry.content,
        "author": build_author_obj(author, request),
        "published": published_str,
        "visibility": entry.visibility,
    }
    if include_comments_likes:
        comments_qs = Comment.objects.filter(entry=entry).select_related("author")
        from .models import Entry as EntryModel
        if entry.visibility == EntryModel.VISIBILITY_FRIENDS:
            friend_ids = _get_friend_ids(author)
            allowed_ids = friend_ids | {author.pk}
            from .views import _get_request_author
            req_author = _get_request_author(request)
            if req_author:
                allowed_ids.add(req_author.pk)
            comments_qs = comments_qs.filter(author_id__in=allowed_ids)
        comments_count = comments_qs.count()
        comments_src = [build_comment_obj(c, request) for c in comments_qs[:5]]
        comments_id = f"{normalize_fqid(entry_id)}/comments"
        data["comments"] = {
            "type": "comments",
            "id": comments_id,
            "web": web,
            "page_number": 1,
            "size": 5,
            "count": comments_count,
            "src": comments_src,
        }

        likes_qs = Like.objects.filter(entry=entry).select_related("author")
        likes_count = likes_qs.count()
        likes_src = [build_like_obj(like, request) for like in likes_qs[:5]]
        likes_id = f"{normalize_fqid(entry_id)}/likes"
        data["likes"] = {
            "type": "likes",
            "id": likes_id,
            "web": web,
            "page_number": 1,
            "size": 50,
            "count": likes_count,
            "src": likes_src,
        }
    return data


def build_comment_obj(comment, request):
    """Build comment dict for API."""
    web_base = request.build_absolute_uri("/").rstrip("/")

    author = comment.author
    entry = comment.entry

    # For entry/comment URLs, the spec uses the entry author's ID,
    # not the comment author's ID.
    entry_author_serial = str(entry.author.id)
    entry_serial = str(entry.id)

    entry_id = build_entry_fqid(entry, request)
    comment_id = build_comment_fqid(comment, request)
    web = _web_from_fqid(entry.remote_fqid) if entry.remote_fqid else f"{web_base}/authors/{entry_author_serial}/entries/{entry_serial}/"

    published = comment.published
    if timezone.is_naive(published):
        published = timezone.make_aware(published)
    published_str = published.strftime("%Y-%m-%dT%H:%M:%S+00:00")

    base = {
        "type": "comment",
        "author": build_author_obj(author, request),
        "comment": comment.comment,
        "contentType": comment.contentType,
        "published": published_str,
        "id": comment_id,
        "entry": entry_id,
        "web": web,
    }

    # Attach likes summary for this comment.
    likes_qs = CommentLike.objects.filter(comment=comment).select_related("author")
    likes_count = likes_qs.count()
    likes_src = [build_comment_like_obj(like, request) for like in likes_qs[:5]]
    likes_id = f"{normalize_fqid(comment_id)}/likes"
    base["likes"] = {
        "type": "likes",
        "id": likes_id,
        "page_number": 1,
        "size": 50,
        "count": likes_count,
        "src": likes_src,
    }
    return base


def build_comment_like_obj(like, request):
    """Build like object for a comment."""
    author = like.author
    comment = like.comment
    like_id = build_like_fqid(like, request)
    comment_fqid = build_comment_fqid(comment, request)

    published = like.published
    if timezone.is_naive(published):
        published = timezone.make_aware(published)
    published_str = published.strftime("%Y-%m-%dT%H:%M:%S+00:00")

    return {
        "type": "like",
        "author": build_author_obj(author, request),
        "published": published_str,
        "id": like_id,
        "object": comment_fqid,
    }


def build_like_obj(like, request):
    """Build like dict for API."""
    author = like.author
    entry = like.entry

    like_id = build_like_fqid(like, request)
    entry_fqid = build_entry_fqid(entry, request)

    published = like.published
    if timezone.is_naive(published):
        published = timezone.make_aware(published)
    published_str = published.strftime("%Y-%m-%dT%H:%M:%S+00:00")

    # Spec-like like object: no extra "likes" key, just the object being liked.
    return {
        "type": "like",
        "author": build_author_obj(author, request),
        "published": published_str,
        "id": like_id,
        "object": entry_fqid,
    }
