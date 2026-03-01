"""
Serializers for API responses per CMPUT 404 project spec.

Author object format: type, id, host, displayName, github, profileImage, web
Entry object format: type, id, title, description, contentType, content, author, published, visibility
"""


def _base_url(request):
    """Build base URL for the node from request (scheme + host)."""
    scheme = request.scheme
    host = request.get_host()
    return f"{scheme}://{host}"


def author_to_json(author, request):
    """
    Serialize Author to API spec format.

    Spec: id = full API URL, host = full API base, web = HTML profile page.
    """
    base = _base_url(request)
    api_base = f"{base}/api/"
    author_id = f"{api_base}authors/{author.id}"
    return {
        "type": "author",
        "id": author_id,
        "host": api_base,
        "displayName": author.displayName,
        "description": getattr(author, "description", "") or "",
        "github": author.github,
        "profileImage": author.profileImage,
        "web": f"{base}/authors/{author.id}",
    }


def entry_to_json(entry, request, include_author=True):
    """
    Serialize Entry to API spec format (minimal - no comments/likes for list view).
    """
    base = _base_url(request)
    api_base = f"{base}/api/"
    entry_id = f"{api_base}authors/{entry.author.id}/entries/{entry.id}"

    data = {
        "type": "entry",
        "id": entry_id,
        "title": entry.title,
        "description": entry.description,
        "contentType": entry.contentType,
        "content": entry.content,
        "published": entry.published.isoformat() + "Z",
        "visibility": entry.visibility,
        "web": f"{base}/authors/{entry.author.id}/entries/{entry.id}",
    }
    if include_author:
        data["author"] = author_to_json(entry.author, request)
    return data
