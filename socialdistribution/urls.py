"""
URL configuration for socialdistribution project.

API prefix: /api/
"""

from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path

from .views import author_profile, edit_author_profile, home

urlpatterns = [
    path("", home),
    path("authors/<uuid:author_id>/", author_profile, name="author_profile"),
    path("authors/<uuid:author_id>/edit/", edit_author_profile, name="edit_author_profile"),
    path("accounts/login/", LoginView.as_view(template_name="login.html"), name="login"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
]
