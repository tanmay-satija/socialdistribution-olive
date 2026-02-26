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
    entry_create,
    entry_detail,
    entry_edit,
    SocialLoginView,
)
from django.contrib.auth.views import LogoutView

urlpatterns = [
    path("", home, name="home"),
    path("public/", public_timeline, name="public_timeline"),
    path("login/", SocialLoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", profile_redirect, name="my_profile"),
    path("authors/<str:author_serial>/", profile_view, name="web_profile"),
    path("authors/<str:author_serial>/edit/", profile_edit, name="web_profile_edit"),
    path("authors/<str:author_serial>/entries/new/", entry_create, name="web_entry_create"),
    path("authors/<str:author_serial>/entries/<str:entry_serial>/", entry_detail, name="web_entry_detail"),
    path("authors/<str:author_serial>/entries/<str:entry_serial>/edit/", entry_edit, name="web_entry_edit"),
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
]
