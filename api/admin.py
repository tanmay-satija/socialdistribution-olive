from django.contrib import admin

from .models import Author, Entry, Follow, FollowRequest, InboxItem, Node


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    """Node admin: add, modify, delete authors (per spec)."""

    list_display = ("id", "displayName", "github", "user", "is_remote")
    search_fields = ("displayName",)
    readonly_fields = ("id",)

    @admin.display(boolean=True, description="Remote")
    def is_remote(self, obj):
        return obj.is_remote


@admin.register(Entry)
class EntryAdmin(admin.ModelAdmin):
    """Node admin: add, modify, delete entries."""

    list_display = ("id", "title", "author", "visibility", "published")
    list_filter = ("visibility",)
    search_fields = ("title", "content")
    readonly_fields = ("id", "published")


@admin.register(Follow)
class FollowAdmin(admin.ModelAdmin):
    list_display = ("follower", "following", "created")
    search_fields = ("follower__displayName", "following__displayName")
    readonly_fields = ("created",)


@admin.register(FollowRequest)
class FollowRequestAdmin(admin.ModelAdmin):
    list_display = ("actor", "object", "status", "created")
    list_filter = ("status",)
    search_fields = ("actor__displayName", "object__displayName")
    readonly_fields = ("created",)


@admin.register(Node)
class NodeAdmin(admin.ModelAdmin):
    """Node admin: manage remote node connections."""

    list_display = ("display_name", "host", "is_active", "created")
    list_filter = ("is_active",)
    search_fields = ("display_name", "host")
    readonly_fields = ("created",)


@admin.register(InboxItem)
class InboxItemAdmin(admin.ModelAdmin):
    list_display = ("recipient", "item_type", "sender", "received")
    list_filter = ("item_type", "received")
    search_fields = ("recipient__displayName", "sender__displayName", "item_id", "summary")
    readonly_fields = ("received", "updated")
