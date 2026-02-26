"""
Context processors for SocialDistribution.

US 6.4: Inject pending follow request count into every template
so the nav bar can display a notification badge site-wide.
"""

from .models import FollowRequest


def follow_requests_count(request):
    """Add pending_follow_requests_count to template context for authenticated users."""
    if not hasattr(request, "user") or not request.user.is_authenticated:
        return {}
    author = getattr(request.user, "author_profile", None)
    if author is None:
        return {}
    count = FollowRequest.objects.filter(
        object=author,
        status=FollowRequest.STATUS_PENDING,
    ).count()
    return {"pending_follow_requests_count": count}
