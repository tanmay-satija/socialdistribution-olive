from django.contrib import admin

from .models import Author


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    """Node admin: add, modify, delete authors (per spec)."""

    list_display = ("id", "displayName", "github", "user")
    search_fields = ("displayName",)
    readonly_fields = ("id",)
