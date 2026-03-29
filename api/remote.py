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
    if result is None:
        logger.warning("Failed to send follow request to %s", inbox_url)
        return False
    if isinstance(result, dict) and result.get("accepted") is True:
        return "accepted"
    local_fqid = actor_obj["id"].rstrip("/")
    followers_url = remote_author.remote_fqid.rstrip("/") + "/followers/?size=200"
    followers_data = _make_request("GET", followers_url, node)
    if followers_data and isinstance(followers_data.get("followers"), list):
        for f in followers_data["followers"]:
            if isinstance(f, dict) and f.get("id", "").rstrip("/") == local_fqid:
                return "accepted"
    return True


def send_follow_acceptance_to_remote(local_author, remote_actor, request):
    """
    Notify a remote node that we accepted their author's follow request.

    When remote_actor sent a follow request to local_author and local_author
    accepted, this POSTs the acceptance to remote_actor's inbox so the
    remote node can update its own state (mark the follow as accepted and
    create the Follow record on their side).
    """
    node = get_node_for_author(remote_actor)
    if node is None:
        logger.warning(
            "No active node for remote author %s — cannot send follow acceptance.",
            remote_actor.remote_fqid,
        )
        return False

    inbox_url = remote_actor.remote_fqid.rstrip("/") + "/inbox/"
    from .utils import build_author_obj
    local_author_obj = build_author_obj(local_author, request)

    follow_obj = {
        "type": "follow",
        "summary": f"{local_author.displayName} accepted {remote_actor.displayName}'s follow request",
        "actor": {
            "type": "author",
            "id": remote_actor.remote_fqid,
            "host": remote_actor.host,
            "displayName": remote_actor.displayName,
            "github": remote_actor.github or "",
            "profileImage": remote_actor.profileImage or "",
        },
        "object": local_author_obj,
        "accepted": True,
    }
    result = _make_request("POST", inbox_url, node, json_data=follow_obj)
    if result is not None:
        logger.info("Sent follow acceptance to %s", inbox_url)
        return True
    logger.warning("Failed to send follow acceptance to %s", inbox_url)
    return False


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
    if data and "items" in data:  # Some nodes use 'items', some 'src'
        return data["items"]
    if data and "src" in data:
        return data["src"]
    return []


def sync_remote_friend_posts(remote_author, request):
    """
    Fetch recent posts from a newly established remote friend and
    store them in the local Entry table (inbox sync).
    """
    from .views import _resolve_entry_from_fqid
    entries_data = fetch_remote_author_entries(remote_author, page=1, size=30)
    for ed in entries_data:
        entry_fqid = ed.get("id")
        if not entry_fqid:
            continue
        # Reuse existing inbox-like logic to store the entry
        from .models import Entry
        import uuid as uuid_mod
        
        title = str(ed.get("title", ""))[:255]
        description = str(ed.get("description", ""))[:500]
        content = str(ed.get("content", ""))
        content_type = str(ed.get("contentType", Entry.CONTENT_PLAIN))[:50]
        visibility = str(ed.get("visibility", Entry.VISIBILITY_PUBLIC))
        
        existing = Entry.objects.filter(remote_fqid=entry_fqid).first()
        if existing:
            existing.visibility = visibility
            existing.save(update_fields=["visibility"])
            continue

        entry_serial = entry_fqid.rstrip("/").rsplit("/", 1)[-1]
        try:
            entry_uuid = uuid_mod.UUID(entry_serial)
        except (ValueError, TypeError):
            entry_uuid = uuid_mod.uuid4()
        
        Entry.objects.get_or_create(
            id=entry_uuid,
            author=remote_author,
            defaults={
                "title": title,
                "description": description,
                "content": content,
                "contentType": content_type,
                "visibility": visibility,
                "remote_fqid": entry_fqid,
            }
        )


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


def send_entry_to_remote_inbox(entry_obj, remote_author):
    """
    POST a serialized entry object to a remote author's inbox.

    US 2.2: When an author creates an entry, the node sends it to
    remote followers/friends via their inbox endpoint.

    Args:
        entry_obj: dict — the fully serialized entry object (from build_entry_obj).
        remote_author: Author model instance with remote_fqid set.

    Returns:
        True if the POST succeeded, False otherwise.
    """
    node = get_node_for_author(remote_author)
    if node is None:
        logger.warning(
            "No active node for remote author %s — cannot deliver entry.",
            remote_author.remote_fqid,
        )
        return False

    inbox_url = remote_author.remote_fqid.rstrip("/") + "/inbox/"
    result = _make_request("POST", inbox_url, node, json_data=entry_obj)
    if result is not None:
        logger.info("Delivered entry to %s", inbox_url)
        return True
    return False


def _send_object_to_remote_inbox(payload, remote_author, object_label):
    """POST a serialized federation object to a specific remote author's inbox."""
    node = get_node_for_author(remote_author)
    if node is None:
        logger.warning(
            "No active node for remote author %s — cannot deliver %s.",
            remote_author.remote_fqid,
            object_label,
        )
        return False

    inbox_url = remote_author.remote_fqid.rstrip("/") + "/inbox/"
    result = _make_request("POST", inbox_url, node, json_data=payload)
    if result is not None:
        logger.info("Delivered %s to %s", object_label, inbox_url)
        return True
    return False


def _remote_recipients_for_entry(entry, exclude_author=None):
    """Return the remote authors who should receive updates for an entry."""
    from .models import Entry as EntryModel, Follow

    if entry.author.is_remote:
        return Author.objects.none()

    if entry.visibility in (EntryModel.VISIBILITY_PUBLIC, EntryModel.VISIBILITY_UNLISTED):
        follower_ids = Follow.objects.filter(
            following=entry.author
        ).values_list("follower_id", flat=True)
    elif entry.visibility == EntryModel.VISIBILITY_FRIENDS:
        following_ids = set(
            Follow.objects.filter(follower=entry.author).values_list("following_id", flat=True)
        )
        follower_ids = (
            Follow.objects.filter(following=entry.author, follower_id__in=following_ids)
            .values_list("follower_id", flat=True)
        )
    else:
        return Author.objects.none()

    recipients = Author.objects.filter(
        id__in=follower_ids,
        remote_fqid__gt="",
    )
    if exclude_author is not None and exclude_author.is_remote:
        recipients = recipients.exclude(pk=exclude_author.pk)
    return recipients


def send_comment_to_remote_inbox(comment, request):
    """
    POST a comment to the remote author's inbox if the entry belongs to a remote author.
    """
    entry = comment.entry
    remote_author = entry.author

    if not remote_author.is_remote:
        return False

    node = get_node_for_author(remote_author)
    if node is None:
        logger.warning("No active node for remote author %s — cannot deliver comment.", remote_author.remote_fqid)
        return False

    from .utils import build_comment_obj
    comment_obj = build_comment_obj(comment, request)
    return _send_object_to_remote_inbox(comment_obj, remote_author, "comment")


def send_like_to_remote_inbox(like, request):
    """
    POST a like to the remote author's inbox if the entry belongs to a remote author.
    """
    entry = like.entry
    remote_author = entry.author

    if not remote_author.is_remote:
        return False

    node = get_node_for_author(remote_author)
    if node is None:
        logger.warning("No active node for remote author %s — cannot deliver like.", remote_author.remote_fqid)
        return False

    from .utils import build_like_obj
    like_obj = build_like_obj(like, request)
    return _send_object_to_remote_inbox(like_obj, remote_author, "like")


def send_comment_like_to_remote_inbox(comment_like, request, target_author=None):
    """
    POST a comment like to the remote author's inbox.
    Defaults to the comment's author if target_author is None.
    """
    comment = comment_like.comment
    target_author = target_author or comment.author

    if not target_author.is_remote:
        return False

    node = get_node_for_author(target_author)
    if node is None:
        logger.warning("No active node for remote author %s — cannot deliver comment like.", target_author.remote_fqid)
        return False

    from .utils import build_comment_like_obj
    like_obj = build_comment_like_obj(comment_like, request)
    return _send_object_to_remote_inbox(like_obj, target_author, "comment like")


def send_comment_to_entry_audience(comment, request, exclude_author=None):
    """Send a comment on a local entry to every remote recipient of that entry."""
    from .utils import build_comment_obj

    recipients = _remote_recipients_for_entry(comment.entry, exclude_author=exclude_author)
    if not recipients:
        return

    comment_obj = build_comment_obj(comment, request)
    for recipient in recipients:
        try:
            _send_object_to_remote_inbox(comment_obj, recipient, "comment")
        except Exception as exc:
            logger.error(
                "Failed to send comment %s to %s: %s",
                comment.id, recipient.remote_fqid, exc,
            )


def send_like_to_entry_audience(like, request, exclude_author=None):
    """Send a like on a local entry to every remote recipient of that entry."""
    from .utils import build_like_obj

    recipients = _remote_recipients_for_entry(like.entry, exclude_author=exclude_author)
    if not recipients:
        return

    like_obj = build_like_obj(like, request)
    for recipient in recipients:
        try:
            _send_object_to_remote_inbox(like_obj, recipient, "like")
        except Exception as exc:
            logger.error(
                "Failed to send like %s to %s: %s",
                like.id, recipient.remote_fqid, exc,
            )


def send_comment_like_to_entry_audience(comment_like, request, exclude_author=None):
    """Send a comment like on a local entry to every remote recipient of that entry."""
    from .utils import build_comment_like_obj

    recipients = _remote_recipients_for_entry(comment_like.comment.entry, exclude_author=exclude_author)
    if not recipients:
        return

    like_obj = build_comment_like_obj(comment_like, request)
    for recipient in recipients:
        try:
            _send_object_to_remote_inbox(like_obj, recipient, "comment like")
        except Exception as exc:
            logger.error(
                "Failed to send comment like %s to %s: %s",
                comment_like.id, recipient.remote_fqid, exc,
            )



def send_entry_to_followers(entry, request):
    """
    Distribute an entry to the inboxes of all remote followers (or friends).

    US 2.2: Public/Unlisted entries go to ALL followers.
             Friends-only entries go to FRIENDS only (mutual follow).

    This function is called after an entry is created or edited.
    It only sends to *remote* followers — local followers already see
    entries via their stream query.
    """
    from .models import Entry as EntryModel, Follow
    from .utils import build_entry_obj

    author = entry.author
    visibility = entry.visibility

    # Don't distribute deleted entries via this path
    if visibility == EntryModel.VISIBILITY_DELETED:
        return

    # Build the full entry object once
    entry_obj = build_entry_obj(entry, request, include_comments_likes=True)

    # Determine which followers should receive this entry
    if visibility in (EntryModel.VISIBILITY_PUBLIC, EntryModel.VISIBILITY_UNLISTED):
        # All followers get public and unlisted entries
        follower_ids = Follow.objects.filter(
            following=author
        ).values_list("follower_id", flat=True)
    elif visibility == EntryModel.VISIBILITY_FRIENDS:
        # Only mutual followers (friends) get friends-only entries
        following_ids = set(
            Follow.objects.filter(follower=author).values_list("following_id", flat=True)
        )
        follower_ids = (
            Follow.objects.filter(following=author, follower_id__in=following_ids)
            .values_list("follower_id", flat=True)
        )
    else:
        return

    # Fetch the remote followers and send to each
    remote_followers = Author.objects.filter(
        id__in=follower_ids,
        remote_fqid__gt="",  # only remote authors (non-empty remote_fqid)
    )

    for follower in remote_followers:
        try:
            send_entry_to_remote_inbox(entry_obj, follower)
        except Exception as exc:
            logger.error(
                "Failed to send entry %s to %s: %s",
                entry.id, follower.remote_fqid, exc,
            )


def send_deleted_entry_to_followers(entry, request, original_visibility):
    """
    US 2.10: Re-send a deleted entry to all remote inboxes it was
    previously sent to, so remote nodes can mark their local copy as
    deleted and stop showing it.

    Public/Unlisted entries were sent to all followers, so the deletion
    goes to all followers. Friends-only entries were sent to friends only,
    so the deletion goes to friends only.

    Args:
        original_visibility: the entry's visibility before it was set to
            DELETED, so we can determine who originally received it.
    """
    from .models import Entry as EntryModel, Follow
    from .utils import build_entry_obj

    author = entry.author

    entry_obj = build_entry_obj(entry, request, include_comments_likes=False)
    entry_obj["visibility"] = "DELETED"

    if original_visibility in (EntryModel.VISIBILITY_PUBLIC, EntryModel.VISIBILITY_UNLISTED):
        # Public/Unlisted entries were sent to all followers
        follower_ids = Follow.objects.filter(
            following=author
        ).values_list("follower_id", flat=True)
    elif original_visibility == EntryModel.VISIBILITY_FRIENDS:
        # Friends-only entries were sent only to mutual followers (friends)
        following_ids = set(
            Follow.objects.filter(follower=author).values_list("following_id", flat=True)
        )
        follower_ids = (
            Follow.objects.filter(following=author, follower_id__in=following_ids)
            .values_list("follower_id", flat=True)
        )
    else:
        return

    remote_followers = Author.objects.filter(
        id__in=follower_ids,
        remote_fqid__gt="",
    )

    for follower in remote_followers:
        try:
            send_entry_to_remote_inbox(entry_obj, follower)
        except Exception as exc:
            logger.error(
                "Failed to send deleted entry %s to %s: %s",
                entry.id, follower.remote_fqid, exc,
            )


def send_past_entries_to_new_follower(author, new_follower, request):
    """
    Send all existing public and unlisted entries to a new follower's inbox.
    
    This is called when a follow request is approved, so the new follower
    can see the author's past entries, not just future ones.
    
    Args:
        author: The Author being followed (whose entries to send)
        new_follower: The Author who just started following (recipient)
        request: The HTTP request object for building URLs
    """
    from .models import Entry as EntryModel
    from .utils import build_entry_obj
    
    # Only send to remote followers
    if not new_follower.remote_fqid:
        return
    
    # Get all public and unlisted entries from the author
    entries = EntryModel.objects.filter(
        author=author,
        visibility__in=[EntryModel.VISIBILITY_PUBLIC, EntryModel.VISIBILITY_UNLISTED]
    ).exclude(
        visibility=EntryModel.VISIBILITY_DELETED
    ).order_by('-published')[:50]  # Limit to most recent 50 entries
    
    # Send each entry to the new follower's inbox
    for entry in entries:
        try:
            entry_obj = build_entry_obj(entry, request, include_comments_likes=True)
            send_entry_to_remote_inbox(entry_obj, new_follower)
        except Exception as exc:
            logger.error(
                "Failed to send past entry %s to new follower %s: %s",
                entry.id, new_follower.remote_fqid, exc,
            )

def push_historical_friends_posts(local_author, remote_friend, request):
    """
    When becoming friends with a remote author, push our recent
    FRIENDS-only posts to their inbox.
    """
    from .models import Entry
    from .utils import build_entry_obj
    
    # Fetch recent FRIENDS-only posts by this local author
    posts = Entry.objects.filter(
        author=local_author,
        visibility=Entry.VISIBILITY_FRIENDS
    ).order_by("-published")[:20]
    
    for p in posts:
        entry_obj = build_entry_obj(p, request, include_comments_likes=True)
        send_entry_to_remote_inbox(entry_obj, remote_friend)
