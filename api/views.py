"""
API views for SocialDistribution.

Placeholder views - implement user stories here.
"""

from django.http import JsonResponse


def _not_implemented(request, *args, **kwargs):
    """Placeholder for unimplemented endpoints."""
    return JsonResponse(
        {"detail": "Not implemented - add user story logic here"},
        status=501,
    )


# Authors
authors_list = _not_implemented
author_detail = _not_implemented

# Following
following_list = _not_implemented
following_detail = _not_implemented

# Followers
followers_list = _not_implemented
follower_detail = _not_implemented

# Follow requests
follow_requests_list = _not_implemented

# Inbox
inbox_post = _not_implemented

# Entries
author_entries_list = _not_implemented
author_entry_detail = _not_implemented
entry_image = _not_implemented

# Comments
entry_comments_list = _not_implemented
entry_comment_detail = _not_implemented
comment_likes_list = _not_implemented

# Likes
entry_likes_list = _not_implemented

# Commented / Liked
commented_list = _not_implemented
commented_detail = _not_implemented
liked_list = _not_implemented
liked_detail = _not_implemented

# By FQID
entry_by_fqid = _not_implemented
entry_image_by_fqid = _not_implemented
entry_comments_by_fqid = _not_implemented
entry_likes_by_fqid = _not_implemented
comment_by_fqid = _not_implemented
like_by_fqid = _not_implemented
