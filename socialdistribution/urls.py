"""
URL configuration for socialdistribution project.

API prefix: /api/
"""

from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path

from .views import (
    author_profile,
    authors_list,
    create_entry,
    edit_author_profile,
    entry_detail,
    home,
    signup,
)

urlpatterns = [
    path("", home),
    path("authors/", authors_list, name="authors_list"),
    path("authors/<uuid:author_id>/", author_profile, name="author_profile"),
    path("authors/<uuid:author_id>/edit/", edit_author_profile, name="edit_author_profile"),
    path("authors/<uuid:author_id>/entries/new/", create_entry, name="create_entry"),
    path("authors/<uuid:author_id>/entries/<uuid:entry_id>/", entry_detail, name="entry_detail"),
    path("accounts/login/", LoginView.as_view(template_name="login.html"), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("accounts/signup/", signup, name="signup"),
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
]
