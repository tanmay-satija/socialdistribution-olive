"""
Helpers for building spec-compliant API responses (author, entry objects).
"""

from django.utils import timezone


def build_author_obj(author, request):
    """Build author dict for API (id, host, displayName, github, profileImage, web)."""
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


def build_entry_obj(entry, request, include_comments_likes=False):
    """Build entry dict for API. include_comments_likes=False for list/create/update."""
    api_base = request.build_absolute_uri("/api/").rstrip("/")
    author = entry.author
    author_serial = str(author.id)
    entry_serial = str(entry.id)
    entry_id = f"{api_base}/authors/{author_serial}/entries/{entry_serial}/"
    web_base = request.build_absolute_uri("/").rstrip("/")
    web = f"{web_base}/authors/{author_serial}/entries/{entry_serial}/"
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
        data["comments"] = {
            "type": "comments",
            "id": f"{api_base}/authors/{author_serial}/entries/{entry_serial}/comments",
            "web": web,
            "page_number": 1,
            "size": 5,
            "count": 0,
            "src": [],
        }
        data["likes"] = {
            "type": "likes",
            "id": f"{api_base}/authors/{author_serial}/entries/{entry_serial}/likes",
            "web": web,
            "page_number": 1,
            "size": 50,
            "count": 0,
            "src": [],
        }
    return data
