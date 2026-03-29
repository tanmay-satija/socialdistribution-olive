"""
Web UI views for SocialDistribution.

User story #7: manage profile in browser.
User stories #8, #10, #12, #13, #14: create/edit entries (plain, markdown, image) in browser.
US 1.4: GitHub activity turned into public entries.
US 2.11: manage/author entries in web browser—no API/Swagger/DRF required.
US 2.12: other authors cannot modify entries (no impersonation).
US 5.3: browse public entries of everyone.
"""

from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.http import HttpResponseForbidden
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from django.db.models import Count, Q

from functools import wraps
from urllib.parse import urlparse

import requests as http_requests

from .models import Author, Entry, Follow, FollowRequest, Comment, Like, CommentLike, InboxItem, Node, are_friends

User = get_user_model()


def _get_author_for_user(user):
    return getattr(user, "author_profile", None)


def _is_entry_author(request, author):
    """
    US 2.12: True iff the authenticated user is the given author.
    Used to enforce: other authors cannot modify my entries (no impersonation).
    """
    me = _get_author_for_user(request.user)
    return me is not None and me.pk == author.pk


class SocialLoginView(LoginView):
    template_name = "registration/login.html"

    def form_valid(self, form):
        messages.success(self.request, f"Welcome back, {form.get_user().username}!")
        return super().form_valid(form)


@login_required
@require_http_methods(["POST"])
def logout_view(request):
    auth_logout(request)
    # Session is flushed on logout, so Django messages would not persist—use query param.
    return redirect(f"{reverse('home')}?logged_out=1")


def signup(request):
    """
    Register a new user and create an Author profile.

    US 8.3: New accounts are created with is_active=False.
    A node admin must set is_active=True (via Django admin) before
    the user can log in.
    """
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        display_name = request.POST.get("display_name", "").strip()
        password1 = request.POST.get("password1", "")
        password2 = request.POST.get("password2", "")

        errors = []
        if not username:
            errors.append("Username is required.")
        if User.objects.filter(username=username).exists():
            errors.append("That username is already taken.")
        if len(password1) < 8:
            errors.append("Password must be at least 8 characters.")
        if password1 != password2:
            errors.append("Passwords do not match.")

        if errors:
            for e in errors:
                messages.error(request, e)
            return render(request, "registration/signup.html", {
                "form": type("F", (), {
                    "errors": True,
                    "username": type("V", (), {"value": username}),
                    "display_name": type("V", (), {"value": display_name}),
                    "non_field_errors": lambda self: [],
                    "__iter__": lambda self: iter([]),
                })(),
            })

        user = User.objects.create_user(username=username, password=password1)
        user.is_active = False
        user.save(update_fields=["is_active"])
        Author.objects.create(
            user=user,
            displayName=display_name or username,
            host=request.build_absolute_uri("/"),
        )
        return render(request, "registration/signup_pending.html")

    return render(request, "registration/signup.html", {"form": None})


def home(request):
    """Landing: link to API and login or profile."""
    return render(request, "base.html")


def public_timeline(request):
    """
    US 5.3: Browse all public entries from every author, most recent first.

    Includes all local public entries (and, once inbox is implemented,
    all public entries received in any inbox).
    """
    qs = Entry.objects.filter(
        visibility=Entry.VISIBILITY_PUBLIC,
    ).select_related("author").annotate(
        likes_count=Count("likes"),
    ).order_by("-published")
    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(50, int(request.GET.get("size", 10))))
    paginator = Paginator(qs, size)
    page = paginator.get_page(page_num)
    return render(request, "public_timeline.html", {
        "entries": page.object_list,
        "page_obj": page,
        "paginator": paginator,
    })


@login_required
def profile_redirect(request):
    """Redirect logged-in user to their profile page."""
    author = _get_author_for_user(request.user)
    if not author:
        return render(request, "no_profile.html")
    return redirect("web_profile", author_serial=str(author.id))


def profile_view(request, author_serial):
    """Public profile page; show edit form only if viewer is the author (#7)."""
    author = get_object_or_404(Author, id=author_serial)
    me = _get_author_for_user(request.user) if request.user.is_authenticated else None
    can_edit = me is not None and me.pk == author.pk

    if author.is_remote:
        is_following = False
        has_pending_request = False
        is_friend = False
        if me and me.pk != author.pk:
            is_following = Follow.objects.filter(follower=me, following=author).exists()
            if not is_following:
                has_pending_request = FollowRequest.objects.filter(
                    actor=me, object=author, status=FollowRequest.STATUS_PENDING,
                ).exists()
            if is_following:
                is_friend = are_friends(me, author)

        entries = Entry.objects.filter(author=author).exclude(
            visibility=Entry.VISIBILITY_DELETED,
        ).annotate(likes_count=Count("likes")).order_by("-published")
        if me is None:
            entries = entries.filter(visibility=Entry.VISIBILITY_PUBLIC)
        else:
            inbox_entry_ids = InboxItem.objects.filter(
                recipient=me,
                entry__author=author,
                entry__isnull=False,
            ).values_list("entry_id", flat=True)
            entries = entries.filter(
                Q(visibility=Entry.VISIBILITY_PUBLIC)
                | Q(visibility__in=[Entry.VISIBILITY_UNLISTED, Entry.VISIBILITY_FRIENDS], id__in=inbox_entry_ids)
            )

        return render(request, "profile.html", {
            "profile_author": author,
            "entries": entries[:20],
            "remote_entries": [],
            "can_edit": False,
            "is_following": is_following,
            "has_pending_request": has_pending_request,
            "is_friend": is_friend,
            "is_remote": True,
            "show_follow_btn": me is not None and me.pk != author.pk,
            "followers_count": 0,
            "following_count": 0,
            "friends_count": 0,
            "pending_requests_count": 0,
        })

    is_following = False
    has_pending_request = False
    is_friend = False
    if me and me.pk != author.pk:
        is_following = Follow.objects.filter(follower=me, following=author).exists()
        if not is_following:
            has_pending_request = FollowRequest.objects.filter(
                actor=me, object=author, status=FollowRequest.STATUS_PENDING,
            ).exists()
        if is_following:
            is_friend = are_friends(me, author)
    if can_edit:
        entries = Entry.objects.filter(author=author).exclude(
            visibility=Entry.VISIBILITY_DELETED,
        ).annotate(likes_count=Count("likes")).order_by("-published")[:20]
    elif is_friend:
        entries = Entry.objects.filter(
            author=author,
            visibility__in=[Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED, Entry.VISIBILITY_FRIENDS],
        ).annotate(likes_count=Count("likes")).order_by("-published")[:20]
    elif is_following:
        entries = Entry.objects.filter(
            author=author,
            visibility__in=[Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED],
        ).annotate(likes_count=Count("likes")).order_by("-published")[:20]
    else:
        entries = Entry.objects.filter(
            author=author, visibility=Entry.VISIBILITY_PUBLIC,
        ).annotate(likes_count=Count("likes")).order_by("-published")[:20]
    followers_count = Follow.objects.filter(following=author).count()
    following_count = Follow.objects.filter(follower=author).count()
    following_ids = Follow.objects.filter(follower=author).values_list("following_id", flat=True)
    friends_count = Follow.objects.filter(following=author, follower_id__in=following_ids).count()
    pending_requests_count = 0
    if can_edit:
        pending_requests_count = FollowRequest.objects.filter(
            object=author, status=FollowRequest.STATUS_PENDING,
        ).count()
    return render(request, "profile.html", {
        "profile_author": author,
        "entries": entries,
        "remote_entries": [],
        "can_edit": can_edit,
        "is_following": is_following,
        "has_pending_request": has_pending_request,
        "is_friend": is_friend,
        "is_remote": False,
        "show_follow_btn": me is not None and me.pk != author.pk,
        "followers_count": followers_count,
        "following_count": following_count,
        "friends_count": friends_count,
        "pending_requests_count": pending_requests_count,
    })


@login_required
@require_http_methods(["GET", "POST"])
def profile_edit(request, author_serial):
    """Edit profile in browser (#7)."""
    author = get_object_or_404(Author, id=author_serial)
    if _get_author_for_user(request.user) is None or _get_author_for_user(request.user).pk != author.pk:
        return redirect("web_profile", author_serial=author_serial)
    if request.method == "POST":
        author.displayName = request.POST.get("display_name", author.displayName)[:255]
        author.github = request.POST.get("github", author.github)[:255]
        author.profileImage = request.POST.get("profile_image", author.profileImage)[:512]
        author.save()
        messages.success(request, "Profile updated successfully.")
        return redirect("web_profile", author_serial=author_serial)
    return render(request, "profile_edit.html", {"profile_author": author})


@login_required
@require_http_methods(["POST"])
def import_github(request, author_serial):
    author = get_object_or_404(Author, id=author_serial)

    if not _is_entry_author(request, author) and not request.user.is_staff:
        return redirect("web_profile", author_serial=author_serial)

    from .github_import import import_github_activity
    count, err = import_github_activity(author)

    if err:
        messages.error(request, f"GitHub import: {err}")
    elif count == 0:
        messages.info(request, "No new GitHub activity to import.")
    else:
        word = "activity" if count == 1 else "activities"
        messages.success(request, f"Imported {count} GitHub {word}.")

    return redirect("web_profile", author_serial=author_serial)


@login_required
@require_http_methods(["GET", "POST"])
def entry_create(request, author_serial):
    """Create entry in browser (#8, #12, #13, #14). US 2.12: only for own profile—redirects others."""
    author = get_object_or_404(Author, id=author_serial)
    if not _is_entry_author(request, author):
        return redirect("web_profile", author_serial=author_serial)
    if request.method == "POST":
        title = request.POST.get("title", "")[:255]
        description = request.POST.get("description", "")[:255]
        content = request.POST.get("content", "")
        content_type = request.POST.get("content_type", Entry.CONTENT_PLAIN)
        visibility = request.POST.get("visibility", Entry.VISIBILITY_PUBLIC)
        if visibility not in dict(Entry.VISIBILITY_CHOICES):
            visibility = Entry.VISIBILITY_PUBLIC
        entry = Entry.objects.create(
            author=author,
            title=title,
            description=description,
            content=content,
            contentType=content_type[:50],
            visibility=visibility,
        )
        # US 2.2: distribute entry to remote followers/friends
        from .remote import send_entry_to_followers
        send_entry_to_followers(entry, request)
        messages.success(request, "Entry published successfully.")
        return redirect("web_profile", author_serial=str(author.id))
    return render(request, "entry_form.html", {
        "profile_author": author,
        "entry": None,
        "is_edit": False,
    })


@require_http_methods(["GET", "POST"])
def entry_detail(request, author_serial, entry_serial):
    """
    Entry detail page: accessible by anyone for PUBLIC and UNLISTED entries,
    and by friends for FRIENDS entries. Deleted entries are hidden from
    everyone except node admins (US 2.9).

    US 5.1 + US 6.6 + US 2.9.
    """
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)
    me = _get_author_for_user(request.user) if request.user.is_authenticated else None
    is_author = me is not None and me.pk == author.pk
    is_admin = request.user.is_authenticated and request.user.is_staff
    if entry.visibility == Entry.VISIBILITY_DELETED and not is_admin:
        return render(request, "entry_not_available.html", {"profile_author": author}, status=404)
    if entry.visibility not in (Entry.VISIBILITY_PUBLIC, Entry.VISIBILITY_UNLISTED) and not is_author and not is_admin:
        if entry.visibility == Entry.VISIBILITY_FRIENDS and me and are_friends(me, author):
            pass
        else:
            return render(request, "entry_not_available.html", {"profile_author": author}, status=403)

    if request.method == "POST":
        if not request.user.is_authenticated or me is None:
            return redirect("login")
        like_action = request.POST.get("like_action")
        comment_like_action = request.POST.get("comment_like_action")
        if like_action in ("like", "unlike"):
            if like_action == "like":
                like_obj, created = Like.objects.get_or_create(author=me, entry=entry)
                if created:
                    if entry.author.is_remote:
                        from .remote import send_like_to_remote_inbox
                        send_like_to_remote_inbox(like_obj, request)
                    else:
                        from .remote import send_like_to_entry_audience
                        send_like_to_entry_audience(like_obj, request)
                messages.success(request, "You liked this entry.")
            else:
                if entry.author.is_remote:
                    messages.warning(request, "Remote nodes do not support unliking.")
                else:
                    Like.objects.filter(author=me, entry=entry).delete()
                    messages.info(request, "Like removed.")
        elif comment_like_action in ("like", "unlike"):
            comment_id = request.POST.get("comment_id")
            try:
                comment = Comment.objects.get(id=comment_id, entry=entry)
            except (Comment.DoesNotExist, ValueError):
                comment = None
            if comment is not None:
                if comment_like_action == "like":
                    clike_obj, created = CommentLike.objects.get_or_create(author=me, comment=comment)
                    if created:
                        # Notify the comment author if they are remote
                        if comment.author.is_remote:
                            from .remote import send_comment_like_to_remote_inbox
                            send_comment_like_to_remote_inbox(clike_obj, request)
                        
                        # Notify the original entry author / audience
                        if entry.author.is_remote:
                            # Only if entry author is different from comment author (to avoid duplicate delivery)
                            if entry.author_id != comment.author_id:
                                from .remote import send_comment_like_to_remote_inbox
                                send_comment_like_to_remote_inbox(clike_obj, request, target_author=entry.author)
                        else:
                            from .remote import send_comment_like_to_entry_audience
                            send_comment_like_to_entry_audience(clike_obj, request)
                    messages.success(request, "You liked this comment.")
                else:
                    if entry.author.is_remote:
                        messages.warning(request, "Remote nodes do not support unliking.")
                    else:
                        CommentLike.objects.filter(author=me, comment=comment).delete()
                        messages.info(request, "Comment like removed.")
        else:
            text = (request.POST.get("comment") or "").strip()
            if text:
                comment_obj = Comment.objects.create(
                    author=me,
                    entry=entry,
                    comment=text,
                    contentType=Entry.CONTENT_PLAIN,
                )
                if entry.author.is_remote:
                    from .remote import send_comment_to_remote_inbox
                    send_comment_to_remote_inbox(comment_obj, request)
                else:
                    from .remote import send_comment_to_entry_audience
                    send_comment_to_entry_audience(comment_obj, request)
                messages.success(request, "Comment posted.")
        return redirect("web_entry_detail", author_serial=str(author.id), entry_serial=str(entry.id))

    can_edit = is_author
    comments = Comment.objects.filter(entry=entry).select_related("author")
    if entry.visibility == Entry.VISIBILITY_FRIENDS and not is_admin:
        friend_ids = set(
            Follow.objects.filter(following=author, follower__in=
                Follow.objects.filter(follower=author).values_list("following_id", flat=True)
            ).values_list("follower_id", flat=True)
        )
        comments = [
            c for c in comments
            if (me and me.pk in friend_ids) or (me and c.author_id == me.pk) or is_author
        ]
    likes_count = Like.objects.filter(entry=entry).count()
    user_has_liked = bool(me and Like.objects.filter(entry=entry, author=me).exists())

    # Attach like metadata to each comment.
    comment_likes = CommentLike.objects.filter(comment__entry=entry).values("comment_id", "author_id")
    likes_by_comment = {}
    for row in comment_likes:
        likes_by_comment.setdefault(row["comment_id"], set()).add(row["author_id"])
    for c in comments:
        liked_authors = likes_by_comment.get(c.id, set())
        c.likes_count = len(liked_authors)
        c.user_has_liked = bool(me and me.pk in liked_authors)
    return render(request, "entry_detail_page.html", {
        "profile_author": author,
        "entry": entry,
        "can_edit": can_edit,
        "comments": comments,
        "likes_count": likes_count,
        "user_has_liked": user_has_liked,
    })


@login_required
@require_http_methods(["POST"])
def entry_delete(request, author_serial, entry_serial):
    """
    US 2.9: Soft-delete an entry (set visibility to DELETED).
    US 2.12: Only the entry's author can delete—redirects others (no impersonation).
    """
    author = get_object_or_404(Author, id=author_serial)
    if not _is_entry_author(request, author):
        return redirect("web_profile", author_serial=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)
    if entry.visibility != Entry.VISIBILITY_DELETED:
        original_visibility = entry.visibility
        entry.visibility = Entry.VISIBILITY_DELETED
        entry.save()
        # US 2.10: re-send deleted entry to remote inboxes
        from .remote import send_deleted_entry_to_followers
        send_deleted_entry_to_followers(entry, request, original_visibility)
        messages.success(request, "Entry deleted.")
    return redirect("web_profile", author_serial=str(author.id))


@login_required
@require_http_methods(["GET", "POST"])
def entry_edit(request, author_serial, entry_serial):
    """Edit entry in browser (#10). US 2.12: only author can edit—redirects others."""
    author = get_object_or_404(Author, id=author_serial)
    entry = get_object_or_404(Entry, author=author, id=entry_serial)
    if not _is_entry_author(request, author):
        return redirect("web_profile", author_serial=author_serial)
    if request.method == "POST":
        entry.title = request.POST.get("title", entry.title)[:255]
        entry.description = request.POST.get("description", entry.description)[:255]
        entry.content = request.POST.get("content", entry.content)
        ct = request.POST.get("content_type", entry.contentType)
        if ct in (
            Entry.CONTENT_PLAIN,
            Entry.CONTENT_MARKDOWN,
            Entry.CONTENT_IMAGE_PNG,
            Entry.CONTENT_IMAGE_JPEG,
            Entry.CONTENT_APPLICATION_BASE64,
        ):
            entry.contentType = ct[:50]
        vis = request.POST.get("visibility", entry.visibility)
        if vis in dict(Entry.VISIBILITY_CHOICES):
            entry.visibility = vis
        entry.save()
        # US 2.4: re-send edited entry to remote followers/friends
        from .remote import send_entry_to_followers
        send_entry_to_followers(entry, request)
        messages.success(request, "Entry updated successfully.")
        return redirect("web_profile", author_serial=str(author.id))
    return render(request, "entry_form.html", {
        "profile_author": author,
        "entry": entry,
        "is_edit": True,
    })


# ----- Following (US 6.1) -----


@login_required
@require_http_methods(["POST"])
def follow_toggle(request, author_serial):
    """
    US 6.1 + 6.2 + 6.3 + 6.5: Toggle follow request / unfollow via POST.

    POST param 'action' = 'follow' | 'unfollow' | 'cancel_request'.
    POST param 'next' = optional URL to redirect to after the action.

    US 6.2: When the target is a remote author, we also POST a follow
    request to the remote node's inbox.
    """
    target = get_object_or_404(Author, id=author_serial)
    me = _get_author_for_user(request.user)
    if me is None or me.pk == target.pk:
        return redirect("web_profile", author_serial=author_serial)
    action = request.POST.get("action", "")
    if action == "follow":
        if not Follow.objects.filter(follower=me, following=target).exists():
            fr, created = FollowRequest.objects.get_or_create(
                actor=me, object=target,
                defaults={"status": FollowRequest.STATUS_PENDING},
            )
            # If they previously unfollowed or were denied, reset to pending
            if not created and fr.status in [FollowRequest.STATUS_DENIED, FollowRequest.STATUS_UNFOLLOWED]:
                fr.status = FollowRequest.STATUS_PENDING
                fr.save()
            if target.is_remote:
                from .remote import send_follow_to_remote_inbox
                result = send_follow_to_remote_inbox(me, target, request)
                if result == "accepted":
                    fr.status = FollowRequest.STATUS_ACCEPTED
                    fr.save()
                    Follow.objects.get_or_create(follower=me, following=target)
                    messages.success(request, f"You are now following {target.displayName}.")
                elif result:
                    messages.success(request, f"Follow request sent to {target.displayName}.")
                else:
                    messages.warning(
                        request,
                        f"Follow request saved locally but could not reach {target.displayName}'s node. "
                        "It may be delivered when the node is reachable.",
                    )
            else:
                messages.success(request, f"Follow request sent to {target.displayName}.")
    elif action == "unfollow":
        Follow.objects.filter(follower=me, following=target).delete()
        # Instead of deleting, mark as UNFOLLOWED to hide their public posts from stream
        FollowRequest.objects.filter(actor=me, object=target).update(status=FollowRequest.STATUS_UNFOLLOWED)
        messages.success(request, f"Unfollowed {target.displayName}.")
    elif action == "cancel_request":
        FollowRequest.objects.filter(
            actor=me, object=target, status=FollowRequest.STATUS_PENDING,
        ).delete()
        messages.info(request, f"Follow request to {target.displayName} cancelled.")
    next_url = request.POST.get("next", "")
    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect("web_profile", author_serial=author_serial)


def following_list_view(request, author_serial):
    """US 6.1: Show the list of authors that author_serial is following."""
    author = get_object_or_404(Author, id=author_serial)
    follows = Follow.objects.filter(follower=author).select_related("following")
    following_authors = [f.following for f in follows]
    follower_ids = set(
        Follow.objects.filter(following=author).values_list("follower_id", flat=True)
    )
    friend_ids = {a.pk for a in following_authors if a.pk in follower_ids}
    for a in following_authors:
        a.is_friend_of_profile = a.pk in friend_ids
    is_own = (
        request.user.is_authenticated
        and _get_author_for_user(request.user)
        and _get_author_for_user(request.user).pk == author.pk
    )
    return render(request, "following_list.html", {
        "profile_author": author,
        "following_authors": following_authors,
        "is_own": is_own,
    })


def followers_list_view(request, author_serial):
    """US 6.1 + 6.8: Show the list of authors who follow author_serial."""
    author = get_object_or_404(Author, id=author_serial)
    follows = Follow.objects.filter(following=author).select_related("follower")
    follower_authors = [f.follower for f in follows]
    following_ids = set(
        Follow.objects.filter(follower=author).values_list("following_id", flat=True)
    )
    friend_ids = {a.pk for a in follower_authors if a.pk in following_ids}
    for a in follower_authors:
        a.is_friend_of_profile = a.pk in friend_ids
    me = _get_author_for_user(request.user) if request.user.is_authenticated else None
    is_own = me is not None and me.pk == author.pk
    my_following_ids = set()
    my_pending_ids = set()
    if me:
        my_following_ids = set(
            Follow.objects.filter(follower=me).values_list("following_id", flat=True)
        )
        my_pending_ids = set(
            FollowRequest.objects.filter(
                actor=me, status=FollowRequest.STATUS_PENDING,
            ).values_list("object_id", flat=True)
        )
    for a in follower_authors:
        a.viewer_follows = a.pk in my_following_ids
        a.viewer_pending = a.pk in my_pending_ids
    return render(request, "followers_list.html", {
        "profile_author": author,
        "follower_authors": follower_authors,
        "is_own": is_own,
    })


def friends_list_view(request, author_serial):
    """
    US 6.7: Show the list of friends (mutual followers) for author_serial.
    If this is the logged-in user's own friends list, show an "Unfriend" button
    that unfollows the friend, thereby ending the friendship.
    """
    author = get_object_or_404(Author, id=author_serial)
    following_ids = set(
        Follow.objects.filter(follower=author).values_list("following_id", flat=True)
    )
    friend_follows = Follow.objects.filter(
        following=author, follower_id__in=following_ids,
    ).select_related("follower")
    friends = [f.follower for f in friend_follows]
    is_own = (
        request.user.is_authenticated
        and _get_author_for_user(request.user)
        and _get_author_for_user(request.user).pk == author.pk
    )
    return render(request, "friends_list.html", {
        "profile_author": author,
        "friends": friends,
        "is_own": is_own,
    })


@login_required
def follow_requests_view(request):
    """
    US 6.3: Show pending follow requests for the logged-in author.
    Approve or deny via POST.
    """
    me = _get_author_for_user(request.user)
    if me is None:
        return render(request, "no_profile.html")
    if request.method == "POST":
        request_actor_id = request.POST.get("actor_id", "")
        decision = request.POST.get("decision", "")
        try:
            actor = Author.objects.get(id=request_actor_id)
        except (Author.DoesNotExist, ValueError):
            return redirect("web_follow_requests")
        fr = FollowRequest.objects.filter(
            actor=actor, object=me, status=FollowRequest.STATUS_PENDING,
        ).first()
        if fr:
            if decision == "approve":
                fr.status = FollowRequest.STATUS_ACCEPTED
                fr.save()
                Follow.objects.get_or_create(follower=actor, following=me)
                if actor.is_remote:
                    from .remote import send_follow_acceptance_to_remote, send_past_entries_to_new_follower
                    ok = send_follow_acceptance_to_remote(me, actor, request)
                    if not ok:
                        messages.warning(
                            request,
                            f"Approved locally but failed to notify {actor.displayName}'s node.",
                        )
                    # Send past entries to the new remote follower
                    send_past_entries_to_new_follower(me, actor, request)
                
                # US 6.6: If mutual (friends), sync historical friends-only posts
                from .models import are_friends
                if are_friends(me, actor):
                    if actor.is_remote:
                        from .remote import sync_remote_friend_posts, push_historical_friends_posts
                        sync_remote_friend_posts(actor, request)
                        push_historical_friends_posts(me, actor, request)


                messages.success(request, f"Approved follow request from {actor.displayName}.")
            elif decision == "deny":
                fr.status = FollowRequest.STATUS_DENIED
                fr.save()
                messages.info(request, f"Denied follow request from {actor.displayName}.")
        return redirect("web_follow_requests")
    pending = FollowRequest.objects.filter(
        object=me, status=FollowRequest.STATUS_PENDING,
    ).select_related("actor")

    suggested = []
    if not pending.exists():
        following_ids = set(
            Follow.objects.filter(follower=me).values_list("following_id", flat=True)
        )
        suggested = Author.objects.exclude(
            pk=me.pk,
        ).exclude(
            pk__in=following_ids,
        ).filter(
            user__is_active=True,
        ).order_by("?")[:5]
        my_pending_ids = set(
            FollowRequest.objects.filter(
                actor=me, status=FollowRequest.STATUS_PENDING,
            ).values_list("object_id", flat=True)
        )
        for a in suggested:
            a.has_pending_request = a.pk in my_pending_ids

    return render(request, "follow_requests.html", {
        "pending_requests": pending,
        "suggested_authors": suggested,
    })


@login_required
def my_stream(request):
    """
    US 6.1 + 6.2 + 6.6 + US 4.2 + US 4.4 + US 4.6: Personal feed.
    US 3.1: Personal stream — all the entries I should know about.

    - Everyone sees PUBLIC entries in their stream (US 4.6).
    - Followers additionally see UNLISTED entries from authors they follow (US 4.2).
    - Friends additionally see FRIENDS entries from mutual followers (US 4.4).
    - US 6.2: Remote entries are rendered from replicated local copies stored via inbox delivery.
    - (i)   All PUBLIC entries my node knows about.
    - (ii)  UNLISTED + FRIENDS-only entries from authors I follow / friends.
    - (iii) Shows the most recent version (queryset reads from DB directly).
    - (iv)  DELETED entries are explicitly excluded.
    """
    me = _get_author_for_user(request.user)
    if me is None:
        return render(request, "no_profile.html")
    following_ids = Follow.objects.filter(follower=me).values_list("following_id", flat=True)
    friend_ids = Follow.objects.filter(
        follower_id__in=following_ids,
        following=me,
    ).values_list("follower_id", flat=True)
    # US 6.1: Authors who were explicitly unfollowed (status=UNFOLLOWED) should be hidden.
    unfollowed_ids = FollowRequest.objects.filter(
        actor=me, status=FollowRequest.STATUS_UNFOLLOWED
    ).values_list("object_id", flat=True)

    remote_entry_ids = InboxItem.objects.filter(
        recipient=me,
        # ensure it's an entry delivery
        entry__isnull=False,
    ).values_list("entry_id", flat=True)
    qs = Entry.objects.exclude(
        visibility=Entry.VISIBILITY_DELETED,
    ).exclude(
        author_id__in=unfollowed_ids,
    ).filter(
        Q(author__remote_fqid="", visibility=Entry.VISIBILITY_PUBLIC)
        | Q(author__remote_fqid="", visibility=Entry.VISIBILITY_UNLISTED, author_id__in=following_ids)
        | Q(author__remote_fqid="", visibility=Entry.VISIBILITY_FRIENDS, author_id__in=friend_ids)
        | Q(author__remote_fqid__gt="", visibility=Entry.VISIBILITY_PUBLIC)
        | Q(author__remote_fqid__gt="", visibility__in=[Entry.VISIBILITY_UNLISTED, Entry.VISIBILITY_FRIENDS], id__in=remote_entry_ids)
    ).select_related("author").annotate(
        likes_count=Count("likes"),
    ).order_by("-published")
    page_num = max(1, int(request.GET.get("page", 1)))
    size = max(1, min(50, int(request.GET.get("size", 10))))
    paginator = Paginator(qs, size)
    page = paginator.get_page(page_num)

    return render(request, "stream.html", {
        "entries": page.object_list,
        "remote_entries": [],
        "page_obj": page,
        "paginator": paginator,
        "my_author": me,
    })


# ========== Remote Authors Discovery (US 6.2) ==========


@login_required
def remote_authors_view(request):
    """
    US 6.2: Browse authors from connected remote nodes.

    Fetches authors from all active remote nodes and displays them
    alongside the user's current follow status.
    """
    me = _get_author_for_user(request.user)
    if me is None:
        return render(request, "no_profile.html")

    from .remote import fetch_remote_authors, get_or_create_remote_author

    selected_node_id = request.GET.get("node", "")
    nodes = Node.objects.filter(is_active=True)
    remote_authors_list = []

    target_nodes = nodes
    if selected_node_id:
        target_nodes = nodes.filter(id=selected_node_id)

    my_host = request.build_absolute_uri("/api/").rstrip("/")
    seen_fqids = set()

    for node in target_nodes:
        try:
            authors_data = fetch_remote_authors(node)
            for ad in authors_data:
                author_obj = get_or_create_remote_author(ad)
                if not author_obj:
                    continue
                if author_obj.pk == me.pk:
                    continue
                fqid = (author_obj.remote_fqid or "").rstrip("/")
                if fqid and fqid.startswith(my_host):
                    continue
                dedup_key = fqid or str(author_obj.pk)
                if dedup_key in seen_fqids:
                    continue
                seen_fqids.add(dedup_key)
                remote_authors_list.append(author_obj)
        except Exception:
            pass

    my_following_ids = set(
        Follow.objects.filter(follower=me).values_list("following_id", flat=True)
    )
    my_pending_ids = set(
        FollowRequest.objects.filter(
            actor=me, status=FollowRequest.STATUS_PENDING,
        ).values_list("object_id", flat=True)
    )
    for a in remote_authors_list:
        a.viewer_follows = a.pk in my_following_ids
        a.viewer_pending = a.pk in my_pending_ids

    return render(request, "remote_authors.html", {
        "remote_authors": remote_authors_list,
        "nodes": nodes,
        "selected_node_id": selected_node_id,
    })


# ========== Custom Admin Panel ==========


def staff_required(view_func):
    @wraps(view_func)
    @login_required
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_staff:
            return HttpResponseForbidden("Staff access required.")
        return view_func(request, *args, **kwargs)
    return _wrapped


@staff_required
def admin_dashboard(request):
    pending_signups = User.objects.filter(is_active=False, is_staff=False).count()
    total_authors = Author.objects.count()
    total_entries = Entry.objects.exclude(visibility=Entry.VISIBILITY_DELETED).count()
    total_users = User.objects.count()
    total_nodes = Node.objects.filter(is_active=True).count()
    return render(request, "admin/dashboard.html", {
        "pending_signups": pending_signups,
        "total_authors": total_authors,
        "total_entries": total_entries,
        "total_users": total_users,
        "total_nodes": total_nodes,
    })


@staff_required
def admin_authors_list(request):
    search = request.GET.get("q", "").strip()
    qs = Author.objects.select_related("user").all()
    if search:
        qs = qs.filter(
            Q(displayName__icontains=search)
            | Q(user__username__icontains=search)
        )
    authors = qs.order_by("displayName")
    return render(request, "admin/authors_list.html", {
        "authors": authors,
        "search": search,
    })


@staff_required
@require_http_methods(["GET", "POST"])
def admin_author_edit(request, author_serial):
    author = get_object_or_404(Author, id=author_serial)
    if request.method == "POST":
        action = request.POST.get("action", "")
        if action == "delete":
            name = author.displayName
            if author.user:
                author.user.delete()
            author.delete()
            messages.success(request, f"Author \"{name}\" deleted.")
            return redirect("admin_authors_list")

        author.displayName = request.POST.get("display_name", author.displayName)[:255]
        author.description = request.POST.get("description", author.description)
        author.github = request.POST.get("github", author.github)[:255]
        author.profileImage = request.POST.get("profile_image", author.profileImage)[:512]
        author.save()
        messages.success(request, f"Author \"{author.displayName}\" updated.")
        return redirect("admin_author_edit", author_serial=str(author.id))
    return render(request, "admin/author_edit.html", {"author": author})


@staff_required
@require_http_methods(["POST"])
def admin_toggle_active(request, author_serial):
    author = get_object_or_404(Author, id=author_serial)
    if author.user:
        author.user.is_active = not author.user.is_active
        author.user.save(update_fields=["is_active"])
        status = "activated" if author.user.is_active else "deactivated"
        messages.success(request, f"Author \"{author.displayName}\" {status}.")
    else:
        messages.error(request, "This author has no linked user account.")
    next_url = request.POST.get("next", "")
    if next_url and next_url.startswith("/"):
        return redirect(next_url)
    return redirect("admin_authors_list")


# ========== Admin Node Management (US 6.2 / US 8.4) ==========


def _test_remote_connection(host, username, password):
    """
    US 8.4 helper: attempt a GET to the remote node's authors endpoint.

    Returns (ok: bool, info: str).  *info* is the auto-discovered node
    display name on success, or an error description on failure.
    """
    url = host.rstrip("/") + "/authors/?size=1"
    try:
        resp = http_requests.get(
            url,
            auth=(username, password),
            headers={"Accept": "application/json"},
            timeout=10,
        )
        if resp.status_code == 200:
            try:
                data = resp.json()
                display_hint = ""
                authors = data.get("authors", [])
                if authors:
                    first_host = (authors[0].get("host") or "").rstrip("/")
                    if first_host:
                        display_hint = urlparse(first_host).hostname or ""
                return True, display_hint
            except ValueError:
                return True, ""
        elif resp.status_code in (401, 403):
            return False, "Authentication failed (HTTP {})".format(resp.status_code)
        else:
            return False, "Remote returned HTTP {}".format(resp.status_code)
    except http_requests.ConnectionError:
        return False, "Could not connect to host"
    except http_requests.Timeout:
        return False, "Connection timed out"
    except http_requests.RequestException as exc:
        return False, str(exc)


@staff_required
@require_http_methods(["POST"])
def admin_node_test(request):
    """
    US 8.4: AJAX endpoint to test a remote node connection.

    Accepts host, username, password via POST and returns a JSON
    response indicating success/failure so the admin gets immediate
    feedback without leaving the page.
    """
    from django.http import JsonResponse

    host = request.POST.get("host", "").strip()
    username = request.POST.get("username", "").strip()
    password = request.POST.get("password", "").strip()

    if not host or not username or not password:
        return JsonResponse({"ok": False, "detail": "Host, username, and password are required."})

    if not host.endswith("/"):
        host += "/"

    ok, info = _test_remote_connection(host, username, password)
    return JsonResponse({
        "ok": ok,
        "detail": info if not ok else "Connection successful.",
        "display_name_hint": info if ok else "",
    })


@staff_required
def admin_nodes_list(request):
    """List all remote nodes."""
    nodes = Node.objects.all()
    return render(request, "admin/nodes_list.html", {"nodes": nodes})


@staff_required
@require_http_methods(["GET", "POST"])
def admin_node_add(request):
    """
    Add a new remote node.

    US 8.4: Connect to remote nodes by entering only URL, username, and
    password.  If display_name is left blank the view attempts to
    auto-discover it from the remote node's API.
    """
    if request.method == "POST":
        host = request.POST.get("host", "").strip()
        display_name = request.POST.get("display_name", "").strip()
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "").strip()
        our_username = request.POST.get("our_username", "").strip()
        our_password = request.POST.get("our_password", "").strip()

        if not host or not username or not password:
            messages.error(request, "Host URL, username, and password are required.")
            return render(request, "admin/node_form.html", {
                "node": None,
                "is_edit": False,
                "form_data": {"host": host, "display_name": display_name,
                              "username": username, "our_username": our_username,
                              "our_password": our_password},
            })

        if not host.endswith("/"):
            host += "/"

        if Node.objects.filter(host=host).exists():
            messages.error(request, f"A node with host '{host}' already exists.")
            return render(request, "admin/node_form.html", {
                "node": None,
                "is_edit": False,
                "form_data": {"host": host, "display_name": display_name,
                              "username": username, "our_username": our_username,
                              "our_password": our_password},
            })

        ok, info = _test_remote_connection(host, username, password)
        if not ok:
            messages.warning(
                request,
                f"Node added but connection test failed: {info}. "
                "Please verify the URL and credentials.",
            )
        else:
            if not display_name and info:
                display_name = info

        Node.objects.create(
            host=host,
            display_name=display_name,
            username=username,
            password=password,
            our_username=our_username,
            our_password=our_password,
        )
        if ok:
            messages.success(request, f"Node '{display_name or host}' added and connection verified.")
        return redirect("admin_nodes_list")

    return render(request, "admin/node_form.html", {
        "node": None,
        "is_edit": False,
        "form_data": {},
    })


@staff_required
@require_http_methods(["GET", "POST"])
def admin_node_edit(request, node_id):
    """Edit an existing remote node."""
    node = get_object_or_404(Node, id=node_id)
    if request.method == "POST":
        action = request.POST.get("action", "")
        if action == "delete":
            name = node.display_name or node.host
            host_prefix = node.host.rstrip("/")
            Author.objects.filter(remote_fqid__startswith=host_prefix, user=None).delete()
            node.delete()
            messages.success(request, f"Node '{name}' deleted.")
            return redirect("admin_nodes_list")

        old_host = node.host
        node.host = request.POST.get("host", node.host).strip()
        if not node.host.endswith("/"):
            node.host += "/"
            
        old_prefix = old_host.rstrip("/")
        new_prefix = node.host.rstrip("/")
        
        node.display_name = request.POST.get("display_name", node.display_name).strip()
        node.username = request.POST.get("username", node.username).strip()
        node.password = request.POST.get("password", node.password).strip()
        node.our_username = request.POST.get("our_username", node.our_username).strip()
        node.our_password = request.POST.get("our_password", node.our_password).strip()
        node.is_active = "is_active" in request.POST
        node.save()
        
        if old_prefix != new_prefix and old_prefix:
            # Cascade the URL update to all remote objects (US 6.2 Ngrok bugfix)
            for a in Author.objects.filter(remote_fqid__startswith=old_prefix):
                a.remote_fqid = a.remote_fqid.replace(old_prefix, new_prefix, 1)
                a.host = node.host
                a.save(update_fields=["remote_fqid", "host"])
            for e in Entry.objects.filter(remote_fqid__startswith=old_prefix):
                e.remote_fqid = e.remote_fqid.replace(old_prefix, new_prefix, 1)
                e.save(update_fields=["remote_fqid"])
            for c in Comment.objects.filter(remote_fqid__startswith=old_prefix):
                c.remote_fqid = c.remote_fqid.replace(old_prefix, new_prefix, 1)
                c.save(update_fields=["remote_fqid"])
            for l in Like.objects.filter(remote_fqid__startswith=old_prefix):
                l.remote_fqid = l.remote_fqid.replace(old_prefix, new_prefix, 1)
                l.save(update_fields=["remote_fqid"])
            for cl in CommentLike.objects.filter(remote_fqid__startswith=old_prefix):
                cl.remote_fqid = cl.remote_fqid.replace(old_prefix, new_prefix, 1)
                cl.save(update_fields=["remote_fqid"])
                
        messages.success(request, f"Node '{node.display_name or node.host}' updated.")
        return redirect("admin_nodes_list")

    return render(request, "admin/node_form.html", {
        "node": node,
        "is_edit": True,
    })
