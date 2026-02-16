"""
URL configuration for socialdistribution project.

API prefix: /api/
"""

from django.contrib import admin
from django.shortcuts import render
from django.urls import include, path


def home(request):
    """Landing page - extend with stream, login, etc."""
    return render(request, "base.html")


urlpatterns = [
    path("", home),
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
]
