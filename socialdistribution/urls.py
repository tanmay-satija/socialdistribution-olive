"""
URL configuration for socialdistribution project.

API prefix: /api/
"""

from django.contrib import admin
from django.urls import include, path

from api.views_web import (
    home,
    public_timeline,
    profile_redirect,
    profile_view,
    profile_edit,
    import_github,
    entry_create,
    entry_detail,
    entry_edit,
    entry_delete,
    follow_toggle,
    following_list_view,
    followers_list_view,
    friends_list_view,
    follow_requests_view,
    my_stream,
    remote_authors_view,
    signup,
    SocialLoginView,
    admin_dashboard,
    admin_authors_list,
    admin_author_edit,
    admin_toggle_active,
    admin_nodes_list,
    admin_node_add,
    admin_node_edit,
    admin_node_test,
)
from django.contrib.auth.views import LogoutView

urlpatterns = [
    path("", home, name="home"),
    path("public/", public_timeline, name="public_timeline"),
    path("stream/", my_stream, name="my_stream"),
    path("follow-requests/", follow_requests_view, name="web_follow_requests"),
    path("remote-authors/", remote_authors_view, name="web_remote_authors"),
    path("login/", SocialLoginView.as_view(), name="login"),
    path("signup/", signup, name="signup"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", profile_redirect, name="my_profile"),
    path("authors/<str:author_serial>/", profile_view, name="web_profile"),
    path("authors/<str:author_serial>/edit/", profile_edit, name="web_profile_edit"),
    path("authors/<str:author_serial>/import-github/", import_github, name="web_import_github"),
    path("authors/<str:author_serial>/follow/", follow_toggle, name="web_follow_toggle"),
    path("authors/<str:author_serial>/following/", following_list_view, name="web_following_list"),
    path("authors/<str:author_serial>/followers/", followers_list_view, name="web_followers_list"),
    path("authors/<str:author_serial>/friends/", friends_list_view, name="web_friends_list"),
    path("authors/<str:author_serial>/entries/new/", entry_create, name="web_entry_create"),
    path("authors/<str:author_serial>/entries/<str:entry_serial>/", entry_detail, name="web_entry_detail"),
    path("authors/<str:author_serial>/entries/<str:entry_serial>/edit/", entry_edit, name="web_entry_edit"),
    path("authors/<str:author_serial>/entries/<str:entry_serial>/delete/", entry_delete, name="web_entry_delete"),
    path("admin/", admin.site.urls),
    path("admin-panel/", admin_dashboard, name="admin_dashboard"),
    path("admin-panel/authors/", admin_authors_list, name="admin_authors_list"),
    path("admin-panel/authors/<str:author_serial>/edit/", admin_author_edit, name="admin_author_edit"),
    path("admin-panel/authors/<str:author_serial>/toggle-active/", admin_toggle_active, name="admin_toggle_active"),
    path("admin-panel/nodes/", admin_nodes_list, name="admin_nodes_list"),
    path("admin-panel/nodes/add/", admin_node_add, name="admin_node_add"),
    path("admin-panel/nodes/test/", admin_node_test, name="admin_node_test"),
    path("admin-panel/nodes/<int:node_id>/edit/", admin_node_edit, name="admin_node_edit"),
    path("api-auth/", include("rest_framework.urls")),
    path("api/", include("api.urls")),
]
