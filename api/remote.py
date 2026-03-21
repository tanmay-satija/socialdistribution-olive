"""
Remote node communication utilities (US 6.2 - follow remote authors).

Provides functions to call remote node APIs using HTTP Basic auth,
fetch remote authors, send follow requests to remote inboxes, and
fetch remote entries.
"""

import logging
from urllib.parse import urlparse

import requests

from .models import Author, Node

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 10


def _get_node_for_host(host_url):
    """Find the active Node whose host matches the given URL's origin."""
    if not host_url:
        return None
    for node in Node.objects.filter(is_active=True):
        if host_url.rstrip("/").startswith(node.host.rstrip("/")):
            return node
    return None


def get_node_for_author(author):
    """Return the Node that owns a remote author, or None."""
    if not author.remote_fqid:
        return None
    return _get_node_for_host(author.remote_fqid)


def _make_request(method, url, node, json_data=None):
    """
    Make an authenticated request to a remote node.
    Returns the parsed JSON response or None on failure.
    """
    try:
        resp = requests.request(
            method,
            url,
            auth=(node.username, node.password),
            json=json_data,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            timeout=REQUEST_TIMEOUT,
        )
        resp.raise_for_status()
        return resp.json()
    except requests.RequestException as exc:
        logger.warning("Remote request %s %s failed: %s", method, url, exc)
        return None
    except ValueError:
        logger.warning("Remote %s %s returned non-JSON", method, url)
        return None


def fetch_remote_authors(node):
    """
    Fetch the list of authors from a remote node.
    Returns a list of author dicts, or an empty list on failure.
    """
    url = node.host.rstrip("/") + "/authors/?size=100"
    data = _make_request("GET", url, node)
    if data and "authors" in data:
        return data["authors"]
    return []


def get_or_create_remote_author(author_data):
    """
    Given a remote author JSON object, get or create a local Author stub.

    Remote authors have user=None and remote_fqid set to the canonical ID
    from the remote node.
    """
    fqid = author_data.get("id", "").rstrip("/")
    if not fqid:
        return None

    existing = Author.objects.filter(remote_fqid=fqid).first()
    if existing:
        existing.displayName = author_data.get("displayName", existing.displayName)
        existing.github = author_data.get("github", existing.github) or ""
        existing.profileImage = author_data.get("profileImage", existing.profileImage) or ""
        existing.host = author_data.get("host", existing.host) or ""
        existing.save()
        return existing

    author = Author.objects.create(
        displayName=author_data.get("displayName", "Remote Author"),
        github=author_data.get("github", "") or "",
        profileImage=author_data.get("profileImage", "") or "",
        host=author_data.get("host", "") or "",
        remote_fqid=fqid,
        user=None,
    )
    return author


def send_follow_to_remote_inbox(local_author, remote_author, request):
    """
    Send a follow request to a remote author's inbox.

    POST to {remote_author_fqid}/inbox/ with a follow object
    containing the local author as actor and remote author as object.
    """
    node = get_node_for_author(remote_author)
    if node is None:
        logger.warning("No active node found for remote author %s", remote_author.remote_fqid)
        return False

    inbox_url = remote_author.remote_fqid.rstrip("/") + "/inbox/"
    from .utils import build_author_obj
    actor_obj = build_author_obj(local_author, request)
    follow_obj = {
        "type": "follow",
        "summary": f"{local_author.displayName} wants to follow {remote_author.displayName}",
        "actor": actor_obj,
        "object": {
            "type": "author",
            "id": remote_author.remote_fqid,
            "host": remote_author.host,
            "displayName": remote_author.displayName,
            "github": remote_author.github or "",
            "profileImage": remote_author.profileImage or "",
            "web": remote_author.remote_fqid.replace("/api/", "/").rstrip("/") + "/",
        },
    }
    result = _make_request("POST", inbox_url, node, json_data=follow_obj)
    return result is not None


def fetch_remote_author_entries(remote_author, page=1, size=10):
    """
    Fetch entries from a remote author's node.
    Returns a list of entry dicts, or an empty list on failure.
    """
    node = get_node_for_author(remote_author)
    if node is None:
        return []

    url = remote_author.remote_fqid.rstrip("/") + f"/entries/?page={page}&size={size}"
    data = _make_request("GET", url, node)
    if data and "src" in data:
        return data["src"]
    return []


def fetch_single_remote_author(fqid):
    """
    Fetch a single author profile from a remote node by FQID.
    Returns the author dict or None.
    """
    node = _get_node_for_host(fqid)
    if node is None:
        return None
    url = fqid.rstrip("/") + "/"
    return _make_request("GET", url, node)
