"""
URL configuration for socialdistribution project.

API prefix: /api/
"""

from django.contrib import admin
from django.urls import include, path

from .views import author_profile, home

urlpatterns = [
    path("", home),
    path("authors/<uuid:author_id>/", author_profile, name="author_profile"),
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
]
