from django.contrib import admin

from .models import Author, Entry


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    """Node admin: add, modify, delete authors (per spec)."""

    list_display = ("id", "displayName", "github", "user")
    search_fields = ("displayName",)
    readonly_fields = ("id",)


@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    """Node admin: add, modify, delete entries."""

    list_display = ("id", "title", "author", "visibility", "published")
    list_filter = ("visibility",)
    search_fields = ("title", "content")
    readonly_fields = ("id", "published")
