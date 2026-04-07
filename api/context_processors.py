"""
Context processors for SocialDistribution.

US 6.4: Inject pending follow request count into every template
so the nav bar can display a notification badge site-wide.
"""

from .models import FollowRequest


def follow_requests_count(request):
    """Add sidebar author context and pending follow request count."""
    if not hasattr(request, "user") or not request.user.is_authenticated:
        return {"current_author": None, "pending_follow_requests_count": 0}

    author = getattr(request.user, "author_profile", None)
    if author is None:
        return {"current_author": None, "pending_follow_requests_count": 0}

    count = FollowRequest.objects.filter(
        object=author,
        status=FollowRequest.STATUS_PENDING,
    ).count()
    return {
        "current_author": author,
        "pending_follow_requests_count": count,
    }
