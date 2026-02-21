"""
Serializers for API responses per CMPUT 404 project spec.

Author object format: type, id, host, displayName, github, profileImage, web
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
