"""
github_import.py — fetch public GitHub events and turn them into entries.
Uses the GitHub Events API: https://docs.github.com/en/rest/activity/events
"""

import json
import re
import ssl
import urllib.error
import urllib.request

from django.conf import settings
from django.utils.dateparse import parse_datetime
from django.utils import timezone


def get_github_username(profile_url):
    if not profile_url or not isinstance(profile_url, str):
        return None
    cleaned = profile_url.strip().rstrip("/")
    m = re.search(r"github\.com/([A-Za-z0-9_-]+)", cleaned, re.IGNORECASE)
    return m.group(1) if m else None


def _build_ssl_ctx():
    # macOS python sometimes ships with an empty cert store
    ctx = ssl.create_default_context()
    if ctx.cert_store_stats()["x509_ca"] > 0:
        return ctx
    for path in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt"):
        try:
            ctx.load_verify_locations(path)
            return ctx
        except (FileNotFoundError, ssl.SSLError):
            pass
    return ctx


def fetch_public_events(username):
    api_url = (
        f"https://api.github.com/users/{username}/events/public?per_page=30"
    )
    req = urllib.request.Request(api_url)
    req.add_header("Accept", "application/vnd.github.v3+json")

    token = getattr(settings, "GITHUB_TOKEN", None)
    if token:
        req.add_header("Authorization", f"token {token}")

    try:
        ctx = _build_ssl_ctx()
        with urllib.request.urlopen(req, timeout=10, context=ctx) as response:
            body = response.read().decode("utf-8")
            return json.loads(body)
    except (urllib.error.URLError, urllib.error.HTTPError,
            json.JSONDecodeError, OSError):
        return None


# maps event type string -> handler function
EVENT_HANDLERS = {}


def _handles(event_type):
    def wrapper(fn):
        EVENT_HANDLERS[event_type] = fn
        return fn
    return wrapper


@_handles("PushEvent")
def _push(repo_name, payload, ts):
    commits = payload.get("commits") or []
    if not commits:
        return None
    n = len(commits)
    branch = (payload.get("ref") or "").rsplit("/", 1)[-1] or "main"
    first_msg = commits[0].get("message", "").split("\n")[0][:200]
    return (
        f"Pushed to {repo_name}",
        f"{n} commit(s) to {branch}",
        first_msg or f"Pushed {n} commit(s)",
        ts,
    )


@_handles("CreateEvent")
def _create(repo_name, payload, ts):
    kind = payload.get("ref_type", "repository")
    ref = payload.get("ref", "")
    label = ref or repo_name
    return (f"Created {kind} in {repo_name}", label,
            f"Created {kind} {label}", ts)


@_handles("IssuesEvent")
def _issues(repo_name, payload, ts):
    action = payload.get("action", "opened")
    issue_title = (payload.get("issue") or {}).get("title", "")[:100]
    return (f"Issue {action} in {repo_name}", issue_title,
            f"Issue {action}: {issue_title}", ts)


@_handles("PullRequestEvent")
def _pr(repo_name, payload, ts):
    action = payload.get("action", "opened")
    pr_title = (payload.get("pull_request") or {}).get("title", "")[:100]
    return (f"Pull request {action} in {repo_name}", pr_title,
            f"PR {action}: {pr_title}", ts)


@_handles("ForkEvent")
def _fork(repo_name, payload, ts):
    dest = (payload.get("forkee") or {}).get("full_name", repo_name)
    return (f"Forked {repo_name}", dest, f"Forked to {dest}", ts)


@_handles("WatchEvent")
def _watch(repo_name, _payload, ts):
    return (f"Starred {repo_name}", repo_name,
            f"Starred {repo_name}", ts)


@_handles("ReleaseEvent")
def _release(repo_name, payload, ts):
    tag = (payload.get("release") or {}).get("tag_name", "")
    label = tag or repo_name
    return (f"Release in {repo_name}", label,
            f"Released {tag or 'new version'}", ts)


def parse_event(event_dict):
    etype = event_dict.get("type", "")
    handler = EVENT_HANDLERS.get(etype)
    if handler is None:
        return None

    repo_name = (event_dict.get("repo") or {}).get("name", "unknown")
    payload = event_dict.get("payload") or {}
    ts = (event_dict.get("created_at") or "")[:19]

    return handler(repo_name, payload, ts)


def import_github_activity(author):
    """Returns (number_created, error_string_or_None)."""
    from .models import Entry

    username = get_github_username(author.github)
    if not username:
        return 0, "No GitHub username in profile"

    raw_events = fetch_public_events(username)
    if raw_events is None:
        return 0, "Could not fetch GitHub activity (check username or rate limit)"

    num_created = 0

    for ev in raw_events:
        gh_id = ev.get("id")
        if not gh_id:
            continue
        if author.entries.filter(github_event_id=gh_id).exists():
            continue

        parsed = parse_event(ev)
        if parsed is None:
            continue

        title, desc, body, ts_str = parsed

        dt = parse_datetime(ts_str) if ts_str else None
        if dt and timezone.is_naive(dt):
            dt = timezone.make_aware(dt)

        new_entry = Entry(
            author=author,
            title=title[:255],
            description=desc[:500],
            content=body[:10000],
            contentType=Entry.CONTENT_PLAIN,
            visibility=Entry.VISIBILITY_PUBLIC,
            github_event_id=gh_id,
        )
        new_entry.save()

        # set published separately so auto_now_add doesn't overwrite it
        if dt:
            Entry.objects.filter(pk=new_entry.pk).update(published=dt)

        num_created += 1

    return num_created, None
