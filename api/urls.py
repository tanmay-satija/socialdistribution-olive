"""
API URL configuration for SocialDistribution.

Matches the API spec structure. Implement views in api/views.py.
"""

from django.urls import path, re_path

from . import views

# Path converter for percent-encoded FQIDs (e.g. http%3A%2F%2Fnode%2Fapi%2Fauthors%2F123)
# Using path() to capture encoded URLs
urlpatterns = [
    # Stream (US 3.1) — local only
    path("stream/", views.stream, name="api_stream"),
    # Authors
    path("authors/", views.authors_list),
    path("authors/<str:author_serial>/", views.author_detail),
    # Following
    path(
        "authors/<str:author_serial>/following/",
        views.following_list,
    ),
    path(
        "authors/<str:author_serial>/following/<path:foreign_author_id>/",
        views.following_detail,
    ),
    # Followers
    path("authors/<str:author_serial>/followers/", views.followers_list),
    path(
        "authors/<str:author_serial>/followers/<path:foreign_author_id>/",
        views.follower_detail,
    ),
    # Friends (US 6.8)
    path("authors/<str:author_serial>/friends/", views.friends_list),
    path(
        "authors/<str:author_serial>/friends/<path:foreign_author_id>/",
        views.friend_detail,
    ),
    # Follow requests
    path("authors/<str:author_serial>/follow_requests/", views.follow_requests_list),
    # Inbox
    re_path(r"^authors/(?P<author_serial>[^/]+)/inbox/?$", views.inbox_post),
    # Entries by author
    path(
        "authors/<str:author_serial>/entries/",
        views.author_entries_list,
    ),
    path(
        "authors/<str:author_serial>/entries/<str:entry_serial>/",
        views.author_entry_detail,
    ),
    path(
        "authors/<str:author_serial>/entries/<str:entry_serial>/image/",
        views.entry_image,
    ),
    path(
        "authors/<str:author_serial>/entries/<str:entry_serial>/comments/",
        views.entry_comments_list,
    ),
    path(
        "authors/<str:author_serial>/entries/<str:entry_serial>/comments/<path:comment_fqid>/likes/",
        views.comment_likes_list,
    ),
    path(
        "authors/<str:author_serial>/entries/<str:entry_serial>/comments/<path:comment_fqid>/",
        views.entry_comment_detail,
    ),
    path(
        "authors/<str:author_serial>/entries/<str:entry_serial>/likes/",
        views.entry_likes_list,
    ),
    # Commented (comments by author)
    path("authors/<str:author_serial>/commented/", views.commented_list),
    path("authors/<str:author_serial>/commented/<str:comment_serial>/", views.commented_detail),
    # Liked (things author liked)
    path("authors/<str:author_serial>/liked/", views.liked_list),
    path("authors/<str:author_serial>/liked/<str:like_serial>/", views.liked_detail),
    # Entry by FQID — specific suffixes MUST come before the generic catch-all
    path("entries/<path:entry_fqid>/image/", views.entry_image_by_fqid),
    path("entries/<path:entry_fqid>/comments/", views.entry_comments_by_fqid),
    path("entries/<path:entry_fqid>/likes/", views.entry_likes_by_fqid),
    path("entries/<path:entry_fqid>/", views.entry_by_fqid),
    # Comment/Like by FQID
    path("commented/<path:comment_fqid>/", views.comment_by_fqid),
    path("liked/<path:like_fqid>/", views.like_by_fqid),
]
