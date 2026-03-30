# SocialDistribution API Documentation

**CMPUT 404 - Project Part 4 (Federation)**

This document describes the REST API for SocialDistribution, a distributed social networking platform. It covers all endpoints implemented across Part 1 (Halfway Prototype), Part 2 (Centralized Prototype), Part 3 (Distributed / Connected Nodes), and Part 4 (Federation with external teams).

---

## Service Information

| Property | Value |
|----------|-------|
| **Base URL** | `http://localhost:8000` (local) / `https://socialdist-3a179dac7e61.herokuapp.com` (production) |
| **API Prefix** | `/api/` |
| **Authentication** | **Session-based** (Django auth) for local users. **HTTP Basic Auth** for node-to-node communication (Part 3). Log in via `POST /login/`; log out via `POST /logout/` (web UI provides forms). |
| **Content Type** | `application/json` for request/response bodies |

---

## Table of Contents

1. [Authors API](#authors-api)
2. [Single Author API](#single-author-api)
3. [Entries API](#entries-api)
4. [Image Entries](#image-entries)
5. [Stream API](#stream-api)
6. [Visibility Rules](#visibility-rules)
7. [Following API](#following-api)
8. [Followers API](#followers-api)
9. [Follow Requests API](#follow-requests-api)
10. [Friends API](#friends-api)
11. [Comments API](#comments-api)
12. [Commented API](#commented-api)
13. [Likes API](#likes-api)
14. [Liked API](#liked-api)
15. [Inbox API](#inbox-api)
16. [FQID-Based Lookups](#fqid-based-lookups)
17. [Node-to-Node Authentication](#node-to-node-authentication) *(Part 3)*
18. [Remote Node Communication](#remote-node-communication) *(Part 3)*
19. [Entry Distribution](#entry-distribution) *(Part 3)*
20. [Admin Node Management](#admin-node-management) *(Part 3)*
21. [Pagination](#pagination)
22. [User Stories Covered (Part 1)](#user-stories-covered-part-1)
23. [User Stories Covered (Part 2)](#user-stories-covered-part-2)
24. [User Stories Covered (Part 3)](#user-stories-covered-part-3)
25. [User Stories Covered (Part 4)](#user-stories-covered-part-4)
26. [Validation: User Stories vs Code](#validation-user-stories-vs-code)

---

## Authors API

### `GET /api/authors/`

**When to use:** To retrieve a paginated list of all native author profiles hosted on this node. Use this when building an authors directory, public timeline, or when a client needs to discover authors native to this node.

**How to use:** Send a GET request. Optionally include `page` and `size` query parameters for pagination.

**Why use it:** Per user story (Identity, Multiple Authors), nodes host multiple authors. This endpoint lets clients list them.

**Why not use it:** If you need a single author's profile, use the Single Author API instead.

#### Query Parameters

| Parameter | Type | Default | Purpose |
|-----------|------|---------|---------|
| `page` | integer | 1 | Page number (1-based) |
| `size` | integer | 10 | Number of authors per page (1–100) |

#### Example Request

```http
GET /api/authors/?page=1&size=5
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "authors",
  "authors": [
    {
      "type": "author",
      "id": "http://localhost:8000/api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/",
      "host": "http://localhost:8000/api/",
      "displayName": "Greg Johnson",
      "github": "http://github.com/gjohnson",
      "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
      "web": "http://localhost:8000/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/"
    }
  ],
  "page_number": 1,
  "size": 5,
  "count": 12
}
```

#### Response Fields

| Field | Type | Purpose |
|-------|------|---------|
| `type` | string | Always `"authors"` |
| `authors` | array | List of author objects |
| `page_number` | integer | Current page |
| `size` | integer | Page size |
| `count` | integer | Total number of authors |

#### Author Object Fields

| Field | Type | Purpose |
|-------|------|---------|
| `type` | string | Always `"author"` |
| `id` | string | Full API URL (FQID) for this author |
| `host` | string | API base URL of the node |
| `displayName` | string | Display name |
| `github` | string | GitHub profile URL |
| `profileImage` | string | URL of profile image |
| `web` | string | HTML profile page URL |

---

## Single Author API

### `GET /api/authors/{AUTHOR_SERIAL}/`

**When to use:** To retrieve a single author's profile by their UUID (serial).

**How to use:** Replace `{AUTHOR_SERIAL}` with the author's UUID, e.g. `0192019f-b832-74b2-b2c4-f7aadc972cb2`.

**Why use it:** Per user story (Consistent Identity), author URLs stay stable. Use this to fetch profile details for display or to check if an author exists.

#### Example Request

```http
GET /api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "author",
  "id": "http://localhost:8000/api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/",
  "host": "http://localhost:8000/api/",
  "displayName": "Lara Croft",
  "github": "http://github.com/laracroft",
  "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
  "web": "http://localhost:8000/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/"
}
```

#### Error Response (404)

```json
{
  "detail": "Not found."
}
```

---

### `PUT /api/authors/{AUTHOR_SERIAL}/`

**When to use:** To update your own profile (display name, description, GitHub, profile image). **User story #7:** Manage profile via API.

**How to use:** Must be authenticated as the author. Send a JSON body with the fields you want to update.

**Why use it:** Per user story (Edit Profile), authors can edit name, description, picture, and GitHub.

**Why not use it:** Unauthenticated requests return 403. You cannot modify another author's profile.

#### Request Body

| Field | Type | Required | Purpose |
|-------|------|----------|---------|
| `displayName` | string | No | Display name (max 255 chars) |
| `description` | string | No | Bio/description (max 2000 chars) |
| `github` | string | No | GitHub URL (max 255 chars) |
| `profileImage` | string | No | Profile image URL (max 512 chars) |

#### Example Request

```http
PUT /api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/
Host: localhost:8000
Content-Type: application/json
Cookie: sessionid=...

{
  "displayName": "Updated Name",
  "github": "https://github.com/updated",
  "profileImage": "https://example.com/new.png"
}
```

#### Example Response (200 OK)

Returns the updated author object (same format as GET).

#### Error Responses

| Status | Condition |
|--------|-----------|
| 403 | Not authenticated or not the author |
| 400 | Invalid JSON body |
| 404 | Author not found |

---

## Entries API

### `GET /api/authors/{AUTHOR_SERIAL}/entries/`

**When to use:** To list an author's entries. **User story #5:** Profile page shows public entries. Unauthenticated users see only public entries; authenticated users see public + unlisted (if follower) or public + unlisted + friends-only (if friend).

**How to use:** GET with optional `page` and `size` for pagination.

**Why use it:** Clients need to display an author's entries on their profile or in a feed.

#### Query Parameters

| Parameter | Type | Default | Purpose |
|-----------|------|---------|---------|
| `page` | integer | 1 | Page number |
| `size` | integer | 10 | Entries per page (1–100) |

#### Example Request

```http
GET /api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/?page=1&size=10
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "entries",
  "page_number": 1,
  "size": 10,
  "count": 3,
  "src": [
    {
      "type": "entry",
      "id": "http://localhost:8000/api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/249/",
      "web": "http://localhost:8000/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/249/",
      "title": "My first post",
      "description": "A test",
      "contentType": "text/plain",
      "content": "Hello world",
      "author": {
        "type": "author",
        "id": "http://localhost:8000/api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/",
        "host": "http://localhost:8000/api/",
        "displayName": "Lara Croft",
        "github": "http://github.com/laracroft",
        "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
        "web": "http://localhost:8000/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/"
      },
      "published": "2025-02-26T12:00:00+00:00",
      "visibility": "PUBLIC",
      "comments": {
        "type": "comments",
        "id": "http://localhost:8000/api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/249/comments",
        "web": "http://localhost:8000/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/249/",
        "page_number": 1,
        "size": 5,
        "count": 0,
        "src": []
      },
      "likes": {
        "type": "likes",
        "id": "http://localhost:8000/api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/249/likes",
        "web": "http://localhost:8000/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/249/",
        "page_number": 1,
        "size": 50,
        "count": 0,
        "src": []
      }
    }
  ]
}
```

#### Entry Object Fields

| Field | Type | Purpose |
|-------|------|---------|
| `type` | string | Always `"entry"` |
| `id` | string | Full API URL (FQID) |
| `web` | string | HTML page URL |
| `title` | string | Entry title |
| `description` | string | Brief description |
| `contentType` | string | `text/plain`, `text/markdown`, `image/png;base64`, `image/jpeg;base64`, or `application/base64` |
| `content` | string | Entry content (plain text, markdown, or base64 for images) |
| `author` | object | Author object |
| `published` | string | ISO 8601 timestamp |
| `visibility` | string | `PUBLIC`, `UNLISTED`, `FRIENDS`, or `DELETED` |
| `comments` | object | Comments summary (when included) |
| `likes` | object | Likes summary (when included) |

---

### `POST /api/authors/{AUTHOR_SERIAL}/entries/`

**When to use:** To create a new entry. **User story #8:** Make entries. Must be authenticated as the author.

**How to use:** POST JSON body with entry fields.

**Why use it:** Authors create entries to share thoughts, plain text, CommonMark, or images.

**Why not use it:** Only the author can create entries for their profile. Other authors cannot modify your entries (US 2.12).

#### Request Body

| Field | Type | Required | Purpose |
|-------|------|----------|---------|
| `title` | string | No | Title (max 255 chars) |
| `description` | string | No | Description (max 255 chars) |
| `content` | string | Yes | Content (plain text, markdown, or base64 for images) |
| `contentType` | string | No | Default `text/plain`. Use `text/markdown`, `image/png;base64`, `image/jpeg;base64`, or `application/base64` |
| `visibility` | string | No | `PUBLIC`, `UNLISTED`, or `FRIENDS`. Default `PUBLIC` (US 4.1) |

#### Example Request (Plain Text – User Story #13, Public – US 4.1)

```http
POST /api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/
Host: localhost:8000
Content-Type: application/json
Cookie: sessionid=...

{
  "title": "Plain text post",
  "description": "A simple post",
  "content": "Just plain text.",
  "contentType": "text/plain",
  "visibility": "PUBLIC"
}
```

#### Example Request (CommonMark – User Story #12)

```http
POST /api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/
Host: localhost:8000
Content-Type: application/json
Cookie: sessionid=...

{
  "title": "Markdown post",
  "content": "**bold** and *italic*",
  "contentType": "text/markdown",
  "visibility": "PUBLIC"
}
```

#### Example Request (Image – User Story #14)

```http
POST /api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/
Host: localhost:8000
Content-Type: application/json
Cookie: sessionid=...

{
  "title": "Tiny PNG",
  "description": "1x1 pixel",
  "content": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
  "contentType": "image/png;base64",
  "visibility": "PUBLIC"
}
```

#### Example Response (201 Created)

Returns the created entry object (same format as GET single entry).

#### Error Responses

| Status | Condition |
|--------|-----------|
| 403 | Not authenticated or not the author |
| 400 | Invalid JSON |

---

### `GET /api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/`

**When to use:** To fetch a single entry. **User story #5.1:** Shareable link – anyone with the link can view public/unlisted entries.

**How to use:** Provide both author and entry UUIDs.

**Why use it:** To display a single entry, or to get the latest version of an entry.

**Visibility rules:** Public and unlisted entries are visible to everyone. Friends-only entries require the viewer to be a friend of the author.

#### Example Request

```http
GET /api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/249/
Host: localhost:8000
```

#### Example Response (200 OK)

Returns a single entry object (same format as in the entries list).

#### Error Response (404)

```json
{
  "detail": "Not found or not allowed"
}
```

---

### `PUT /api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/`

**When to use:** To update an entry. **User story #10:** Edit entries locally. Must be authenticated as the author.

**How to use:** PUT with JSON body containing fields to update.

**Why use it:** Authors can fix typos or update content without deleting and re-creating.

**Why not use it:** Only the entry's author can edit it. Other authors cannot modify your entries (US 2.12).

#### Request Body

Same fields as POST (title, description, content, contentType, visibility). Only include fields you want to change.

#### Example Request

```http
PUT /api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/249/
Host: localhost:8000
Content-Type: application/json
Cookie: sessionid=...

{
  "title": "Edited title",
  "content": "Edited content",
  "contentType": "text/plain",
  "visibility": "PUBLIC"
}
```

#### Example Response (200 OK)

Returns the updated entry object.

#### Error Responses

| Status | Condition |
|--------|-----------|
| 403 | Not the author |
| 404 | Entry not found |

---

### `DELETE /api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/`

**When to use:** To soft-delete an entry. **User story #2.9:** Delete entries locally. The entry is marked as DELETED and hidden from UI/API (except for node admins).

**How to use:** DELETE request. Must be authenticated as the author.

**Why use it:** Authors can remove entries that are outdated or made by mistake.

#### Example Request

```http
DELETE /api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/249/
Host: localhost:8000
Cookie: sessionid=...
```

#### Example Response (200 OK)

```json
{
  "detail": "Entry deleted."
}
```

---

## Image Entries

### `GET /api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/image/`

**When to use:** To retrieve an image entry as binary data. **User story #14:** Entries can be images. Use this when the entry's `contentType` is `image/png;base64`, `image/jpeg;base64`, or `application/base64`.

**How to use:** GET request. Returns raw image bytes with appropriate `Content-Type` header.

**Why use it:** Enables `<img src=".../image/">` or proxy/caching of images. CommonMark entries can link to image entries.

**Why not use it:** Returns 404 if the entry is not an image (e.g. text/plain).

#### Example Request

```http
GET /api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/abc123/image/
Host: localhost:8000
```

#### Example Response (200 OK)

- **Content-Type:** `image/png`, `image/jpeg`, or `application/octet-stream`
- **Body:** Raw binary image data

#### Error Responses

| Status | Condition |
|--------|-----------|
| 404 | Entry not found, not an image, or not visible to requester |

---

## Stream API

### `GET /api/stream/`

**When to use:** To get the authenticated author's personal stream. **User story #3.1:** Stream shows all entries the author should know about. **User story #3.2:** Sorted most recent first.

**How to use:** GET with optional `page` and `size`. **Requires authentication.**

**Why use it:** The stream combines public entries from the node, unlisted entries from followed authors, and friends-only entries from friends.

**Why not use it:** Unauthenticated requests return 403.

#### User Stories Implemented

| US | User Story | Implementation |
|----|------------|-----------------|
| **US 3.1** | As an author, I want a "stream" which shows all the entries I should know about, so I don't have to switch between different pages. | Stream includes: (i) all PUBLIC entries on the node, (ii) UNLISTED entries from authors you follow, (iii) FRIENDS-only entries from friends. DELETED entries excluded. Explicitly excludes PUBLIC entries from authors you have UNFOLLOWED. |
| **US 3.2** | As an author, I want my "stream" page to be sorted with the most recent entries first. | `order_by("-published")` in `api/views.py` (stream) and `api/views_web.py` (my_stream). |

#### Query Parameters

| Parameter | Type | Default | Purpose |
|-----------|------|---------|---------|
| `page` | integer | 1 | Page number |
| `size` | integer | 10 | Entries per page (1–100) |

#### Example Request

```http
GET /api/stream/?page=1&size=10
Host: localhost:8000
Cookie: sessionid=...
```

#### Example Response (200 OK)

Same format as `GET /api/authors/{id}/entries/` – `type`, `page_number`, `size`, `count`, `src` (array of entry objects).

#### Error Response (403)

```json
{
  "detail": "Authentication required."
}
```

---

## Visibility Rules

The following visibility user stories are implemented. Entries can be `PUBLIC`, `UNLISTED`, `FRIENDS`, or `DELETED`.

| US | User Story | Implementation |
|----|------------|-----------------|
| **US 4.1** | As an author, I want to be able to make my entries "public", so that everyone can see them. | `visibility: "PUBLIC"` in POST/PUT. Default for new entries. Stream includes all public entries. |
| **US 4.5** | As an author, I want anyone following me to see my unlisted and public entries in their stream. | Stream: `Q(visibility=UNLISTED, author_id__in=following_ids)` (api/views.py:287). |
| **US 4.6** | As an author, I want everyone to see my public entries in their stream. | Stream: `Q(visibility=Entry.VISIBILITY_PUBLIC)` with no author filter (api/views.py:286). |
| **US 4.7** | As an author, I want everyone to be able to see my public and unlisted entries, if they have a link to it. | `entry_detail` and `author_entry_detail` allow access for PUBLIC and UNLISTED without friend/follow checks (e.g. api/views.py:186–187). |
| **US 4.8** | As an author, I don't want anyone who isn't a friend to be able to see my friends-only entries and images. | `are_friends()` check in `author_entry_detail` and `entry_detail`; friends-only entries only visible to friends (api/views.py:191–194). |
| **US 4.9** | As an author, I don't want anyone except the node admin to see my deleted entries. | `_is_node_admin()` / `is_staff` check; deleted entries return 404 for non-admins (api/views.py:184–185, api/views_web.py:218–220). |
| **US 4.10** | As an author, entries I create should always be visible to me until they are deleted. | In `author_entries_list`, when requester is the author, queryset excludes only DELETED (api/views.py:118–133). Author sees all their non-deleted entries. |

#### Visibility Summary

| Visibility | Who can see entries | Who can see comments | API |
|------------|---------------------|----------------------|-----|
| **PUBLIC** | Everyone (stream + link) | Everyone | Default. No filter. |
| **UNLISTED** | Followers (stream) + anyone with link | Everyone | Entry detail allows unauthenticated. |
| **FRIENDS** | Friends only (stream + link) | Friends + comment author | `are_friends()` check. |
| **DELETED** | Node admin only | Nobody | `is_staff` check; 404 for others. |

**Friends-Only Comment Visibility (US 7.5):** Comments on friends-only entries are visible only to the entry author's friends and the comment's own author. This filtering is applied in `entry_comments_list` and `build_entry_obj` when embedding comments.

---

## Following API

### `GET /api/authors/{AUTHOR_SERIAL}/following/`

**When to use:** To list authors that `AUTHOR_SERIAL` is following. **User story #6.1:** Follow local authors.

**How to use:** GET with optional `page` and `size` query parameters.

**Why use it:** To display who an author is following on their profile page or in a following list.

**Why not use it:** If you need to check a single follow relationship, use the detail endpoint below.

#### Query Parameters

| Parameter | Type | Default | Purpose |
|-----------|------|---------|---------|
| `page` | integer | 1 | Page number (1-based) |
| `size` | integer | 10 | Authors per page (1–100) |

#### Example Response (200 OK)

```json
{
  "type": "following",
  "following": [
    {
      "type": "author",
      "id": "http://localhost:8000/api/authors/222/",
      "host": "http://localhost:8000/api/",
      "displayName": "Lara Croft",
      "github": "http://github.com/laracroft",
      "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
      "web": "http://localhost:8000/authors/222/"
    }
  ],
  "page_number": 1,
  "size": 10,
  "count": 1
}
```

---

### `GET /api/authors/{AUTHOR_SERIAL}/following/{FOREIGN_AUTHOR_FQID}`

**When to use:** To check if `AUTHOR_SERIAL` follows `FOREIGN_AUTHOR_FQID`. Returns 200 with the followed author's object if yes, 404 if not.

**How to use:** `FOREIGN_AUTHOR_FQID` must be percent-encoded, e.g. `http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F222%2F`.

**Why use it:** To verify a follow relationship exists before displaying follow/unfollow buttons.

#### Example Request

```http
GET /api/authors/111/following/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F222%2F
Host: localhost:8000
```

#### Example Response (200 OK)

Returns the followed author's author object.

#### Error Response (404)

```json
{
  "detail": "Not following."
}

---

### `PUT /api/authors/{AUTHOR_SERIAL}/following/{FOREIGN_AUTHOR_FQID}`

**When to use:** To follow another author. **User story #6.1:** Follow local authors. Creates a follow request if the target requires approval, and instantly routes it to their inbox if the target is a remote node. **Requires authentication as AUTHOR_SERIAL.**

**How to use:** PUT with percent-encoded foreign author FQID.

**Why use it:** Authors follow others to see their entries in their stream.

#### Example Response (200 OK)

```json
{
  "type": "follow",
  "summary": "Greg wants to follow Lara",
  "actor": { "type": "author", "id": "...", "displayName": "Greg Johnson" },
  "object": { "type": "author", "id": "...", "displayName": "Lara Croft" }
}
```

#### Error Responses

| Status | Condition |
|--------|-----------|
| 403 | Not authenticated |
| 400 | Cannot follow yourself |
| 404 | Foreign author not found |

---

### `DELETE /api/authors/{AUTHOR_SERIAL}/following/{FOREIGN_AUTHOR_FQID}`

**When to use:** To unfollow an author. **User story #6.5:** Unfollow authors. **User story #45:** Unfriend by unfollowing. **Requires authentication as AUTHOR_SERIAL.**

**How to use:** DELETE with percent-encoded foreign author FQID.

**Why use it:** Authors can unfollow others to stop seeing their entries. The API persistently flags the target as `UNFOLLOWED` so their future public entries are explicitly hidden from your stream. Unfollowing a friend breaks the friendship (US 6.7).

#### Example Request

```http
DELETE /api/authors/111/following/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F222%2F
Host: localhost:8000
Cookie: sessionid=...
```

#### Example Response (200 OK)

```json
{
  "detail": "Unfollowed."
}
```

#### Error Response (403)

```json
{
  "detail": "Authentication required."
}

---

## Followers API

### `GET /api/authors/{AUTHOR_SERIAL}/followers/`

**When to use:** To list authors who follow `AUTHOR_SERIAL`. **User story #46:** My node knows about my followers.

**How to use:** GET with optional `page` and `size` query parameters for pagination.

**Why use it:** To display a follower list on an author's profile page.

**Why not use it:** If you need to check a single follower, use the detail endpoint below.

#### Query Parameters

| Parameter | Type | Default | Purpose |
|-----------|------|---------|---------|
| `page` | integer | 1 | Page number (1-based) |
| `size` | integer | 10 | Followers per page (1–100) |

#### Example Request

```http
GET /api/authors/222/followers/?page=1&size=10
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "followers",
  "followers": [
    {
      "type": "author",
      "id": "http://localhost:8000/api/authors/111/",
      "host": "http://localhost:8000/api/",
      "displayName": "Greg Johnson",
      "github": "http://github.com/gjohnson",
      "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
      "web": "http://localhost:8000/authors/111/"
    }
  ],
  "page_number": 1,
  "size": 10,
  "count": 1
}
```

#### Response Fields

| Field | Type | Purpose |
|-------|------|---------|
| `type` | string | Always `"followers"` |
| `followers` | array | List of follower author objects |
| `page_number` | integer | Current page (e.g. `1`) |
| `size` | integer | Page size (e.g. `10`) |
| `count` | integer | Total number of followers |

---

### `GET /api/authors/{AUTHOR_SERIAL}/followers/{FOREIGN_AUTHOR_FQID}`

**When to use:** To check if `FOREIGN_AUTHOR_FQID` is a follower of `AUTHOR_SERIAL`. Returns 200 with the follower's author object if yes, 404 if no.

**How to use:** `FOREIGN_AUTHOR_FQID` must be percent-encoded, e.g. `http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F111%2F`.

**Why use it:** To confirm whether a specific author is already following you before taking follow-related actions.

#### Example Request

```http
GET /api/authors/222/followers/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F111%2F
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "author",
  "id": "http://localhost:8000/api/authors/111/",
  "host": "http://localhost:8000/api/",
  "displayName": "Greg Johnson",
  "github": "http://github.com/gjohnson",
  "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
  "web": "http://localhost:8000/authors/111/"
}
```

#### Error Response (404)

```json
{
  "detail": "Not a follower."
}
```

---

### `PUT /api/authors/{AUTHOR_SERIAL}/followers/{FOREIGN_AUTHOR_FQID}`

**When to use:** To accept a pending follow request from `FOREIGN_AUTHOR_FQID`. **User story #6.3:** Approve follow requests. **Requires authentication as AUTHOR_SERIAL.**

**How to use:** PUT with percent-encoded foreign author FQID. There must be a pending follow request from the foreign author to accept.

**Why use it:** When someone requests to follow you, you accept via this endpoint. Once accepted, a `Follow` record is created and the requester becomes your follower.

**Why not use it:** Returns 404 if there is no pending follow request from that author.

#### Example Request

```http
PUT /api/authors/222/followers/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F111%2F
Host: localhost:8000
Cookie: sessionid=...
```

#### Example Response (200 OK)

Returns the accepted follower's author object.

#### Error Responses

| Status | Condition |
|--------|-----------|
| 403 | Not authenticated as AUTHOR_SERIAL |
| 404 | No pending follow request from that author |

---

### `DELETE /api/authors/{AUTHOR_SERIAL}/followers/{FOREIGN_AUTHOR_FQID}`

**When to use:** To deny a follow request or remove an existing follower. **User story #6.3:** Deny follow requests.

**How to use:** DELETE with percent-encoded foreign author FQID. **Requires authentication as AUTHOR_SERIAL.**

**Why use it:** To reject unwanted follow requests or remove followers you no longer want.

#### Example Request

```http
DELETE /api/authors/222/followers/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F111%2F
Host: localhost:8000
Cookie: sessionid=...
```

#### Example Response (200 OK)

```json
{
  "detail": "Follower removed / request denied."
}
```

#### Error Response (403)

```json
{
  "detail": "Authentication required."
}

---

## Follow Requests API

### `GET /api/authors/{AUTHOR_SERIAL}/follow_requests/`

**When to use:** To list pending follow requests for the author. **User story #6.4:** Know if you have follow requests. **Requires authentication as the author.**

**How to use:** GET request.

#### Example Response (200 OK)

```json
{
  "type": "follow_requests",
  "items": [
    {
      "type": "follow",
      "summary": "Greg wants to follow Lara",
      "actor": {
        "type": "author",
        "id": "http://localhost:8000/api/authors/111/",
        "displayName": "Greg Johnson"
      },
      "object": {
        "type": "author",
        "id": "http://localhost:8000/api/authors/222/",
        "displayName": "Lara Croft"
      }
    }
  ]
}
```

#### Error Response (403)

```json
{
  "detail": "Authentication required."
}
```

---

## Friends API

*(New in Part 2 — User Stories #44, #45, #46)*

### `GET /api/authors/{AUTHOR_SERIAL}/friends/`

**When to use:** To list an author's friends (mutual followers). **User story #46:** My node will know about my friends.

**How to use:** GET with optional `page` and `size`. Two authors are friends when they both follow each other.

**Why use it:** Friends see each other's friends-only entries. This endpoint lets clients display a friend list.

**Why not use it:** If you only need to check a single friendship, use the detail endpoint below.

#### Example Request

```http
GET /api/authors/111/friends/?page=1&size=10
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "friends",
  "friends": [
    {
      "type": "author",
      "id": "http://localhost:8000/api/authors/222/",
      "host": "http://localhost:8000/api/",
      "displayName": "Lara Croft",
      "github": "http://github.com/laracroft",
      "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
      "web": "http://localhost:8000/authors/222/"
    }
  ],
  "page_number": 1,
  "size": 10,
  "count": 1
}
```

---

### `GET /api/authors/{AUTHOR_SERIAL}/friends/{FOREIGN_AUTHOR_FQID}/`

**When to use:** To check if two authors are friends (mutual followers). Returns 200 with the friend's author object if yes, 404 if not.

**How to use:** `FOREIGN_AUTHOR_FQID` must be percent-encoded, e.g. `http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F222%2F`.

**Why use it:** To determine whether friends-only entries should be visible to a particular author, or to display friendship status in the UI.

#### Example Request

```http
GET /api/authors/111/friends/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F222%2F
Host: localhost:8000
```

#### Example Response (200 OK — friends)

```json
{
  "type": "author",
  "id": "http://localhost:8000/api/authors/222/",
  "host": "http://localhost:8000/api/",
  "displayName": "Lara Croft",
  "github": "http://github.com/laracroft",
  "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
  "web": "http://localhost:8000/authors/222/"
}
```

#### Error Response (404 — not friends)

```json
{
  "detail": "Not friends."
}
```

---

## Comments API

*(New in Part 2 — User Stories #47, #51)*

### `GET /api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/`

**When to use:** To retrieve a paginated list of comments on an entry. **User story #50:** See likes/comments on entries.

**How to use:** GET with optional `page` and `size`.

**Why use it:** Readers want to see the discussion on an entry. The entry object embeds the first 5 comments, but this endpoint provides full paginated access.

**Why not use it:** If you only need a quick preview, the embedded `comments` field in the entry object already has the first page.

#### Query Parameters

| Parameter | Type | Default | Purpose |
|-----------|------|---------|---------|
| `page` | integer | 1 | Page number (1-based) |
| `size` | integer | 10 | Comments per page (1–100) |

#### Example Request

```http
GET /api/authors/222/entries/249/comments/?page=1&size=5
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "comments",
  "id": "http://localhost:8000/api/authors/222/entries/249/comments",
  "web": "http://localhost:8000/authors/222/entries/249/",
  "page_number": 1,
  "size": 5,
  "count": 12,
  "src": [
    {
      "type": "comment",
      "author": {
        "type": "author",
        "id": "http://localhost:8000/api/authors/111/",
        "host": "http://localhost:8000/api/",
        "displayName": "Greg Johnson",
        "github": "http://github.com/gjohnson",
        "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
        "web": "http://localhost:8000/authors/111/"
      },
      "comment": "Sick Olde English",
      "contentType": "text/markdown",
      "published": "2025-03-09T13:07:04+00:00",
      "id": "http://localhost:8000/api/authors/111/commented/aaa-bbb-ccc",
      "entry": "http://localhost:8000/api/authors/222/entries/249",
      "web": "http://localhost:8000/authors/111/entries/249/",
      "likes": {
        "type": "likes",
        "id": "http://localhost:8000/api/authors/111/commented/aaa-bbb-ccc/likes",
        "page_number": 1,
        "size": 50,
        "count": 0,
        "src": []
      }
    }
  ]
}
```

#### Comment Object Fields

| Field | Type | Purpose |
|-------|------|---------|
| `type` | string | Always `"comment"` |
| `author` | object | Author object of the commenter |
| `comment` | string | The comment text |
| `contentType` | string | `text/plain` or `text/markdown` |
| `published` | string | ISO 8601 timestamp |
| `id` | string | FQID of the comment (on the commenter's node) |
| `entry` | string | FQID of the entry being commented on |
| `web` | string | HTML page URL |
| `likes` | object | Embedded likes summary for this comment |

---

### `POST /api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/`

**When to use:** To add a comment on an entry. **User story #47:** Comment on entries I can access. Must be authenticated.

**How to use:** POST JSON body with `comment` and optionally `contentType`.

**Why use it:** Authors want to comment on entries they can access to make a witty reply.

#### Request Body

| Field | Type | Required | Purpose |
|-------|------|----------|---------|
| `comment` | string | Yes | The comment text (must not be empty) |
| `contentType` | string | No | Default `text/plain`. Also supports `text/markdown` |

#### Example Request

```http
POST /api/authors/222/entries/249/comments/
Host: localhost:8000
Content-Type: application/json
Cookie: sessionid=...

{
  "comment": "This is a great entry!",
  "contentType": "text/plain"
}
```

#### Example Response (201 Created)

Returns the created comment object (same format as in comments list).

#### Error Responses

| Status | Condition |
|--------|-----------|
| 403 | Not authenticated |
| 400 | Empty or missing `comment` field, or invalid JSON |
| 404 | Entry not found, deleted, or not visible to commenter |

---

### `GET /api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/{REMOTE_COMMENT_FQID}/`

**When to use:** To retrieve a single comment on an entry by its FQID.

**How to use:** `REMOTE_COMMENT_FQID` should be percent-encoded. The last path segment (UUID) is extracted for lookup.

**Why use it:** To fetch details about a specific comment, e.g. after receiving a notification or inbox delivery.

#### Example Request

```http
GET /api/authors/222/entries/249/comments/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F111%2Fcommented%2Faaa-bbb-ccc/
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "comment",
  "author": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/111/",
    "host": "http://localhost:8000/api/",
    "displayName": "Greg Johnson",
    "github": "http://github.com/gjohnson",
    "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
    "web": "http://localhost:8000/authors/111/"
  },
  "comment": "Sick Olde English",
  "contentType": "text/markdown",
  "published": "2025-03-09T13:07:04+00:00",
  "id": "http://localhost:8000/api/authors/111/commented/aaa-bbb-ccc",
  "entry": "http://localhost:8000/api/authors/111/entries/249",
  "web": "http://localhost:8000/authors/111/entries/249/",
  "likes": {
    "type": "likes",
    "id": "http://localhost:8000/api/authors/111/commented/aaa-bbb-ccc/likes",
    "page_number": 1,
    "size": 50,
    "count": 0,
    "src": []
  }
}
```

#### Error Responses

| Status | Condition |
|--------|-----------|
| 404 | Comment not found, entry not found, or not visible |

---

## Commented API

*(New in Part 2)*

### `GET /api/authors/{AUTHOR_SERIAL}/commented/`

**When to use:** To get a paginated list of all comments that an author has made across all entries.

**How to use:** GET with optional `page` and `size`.

**Why use it:** To see a history of an author's comments. Useful for profile pages or activity feeds.

#### Example Request

```http
GET /api/authors/111/commented/?page=1&size=10
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "comments",
  "id": "http://localhost:8000/api/authors/111/commented",
  "page_number": 1,
  "size": 10,
  "count": 5,
  "src": [
    {
      "type": "comment",
      "author": {
        "type": "author",
        "id": "http://localhost:8000/api/authors/111/",
        "host": "http://localhost:8000/api/",
        "displayName": "Greg Johnson",
        "github": "http://github.com/gjohnson",
        "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
        "web": "http://localhost:8000/authors/111/"
      },
      "comment": "Sick Olde English",
      "contentType": "text/markdown",
      "published": "2025-03-09T13:07:04+00:00",
      "id": "http://localhost:8000/api/authors/111/commented/aaa-bbb-ccc",
      "entry": "http://localhost:8000/api/authors/222/entries/249",
      "web": "http://localhost:8000/authors/111/entries/249/",
      "likes": {
        "type": "likes",
        "id": "http://localhost:8000/api/authors/111/commented/aaa-bbb-ccc/likes",
        "page_number": 1,
        "size": 50,
        "count": 0,
        "src": []
      }
    }
  ]
}
```

---

### `GET /api/authors/{AUTHOR_SERIAL}/commented/{COMMENT_SERIAL}/`

**When to use:** To retrieve a specific comment by the author, using the comment's UUID (serial).

**How to use:** Provide both author UUID and comment UUID in the path.

**Why use it:** To look up the details of a specific comment an author has made, e.g. when you have the comment's serial from a notification or like.

#### Example Request

```http
GET /api/authors/111/commented/aaa-bbb-ccc/
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "comment",
  "author": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/111/",
    "host": "http://localhost:8000/api/",
    "displayName": "Greg Johnson",
    "github": "http://github.com/gjohnson",
    "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
    "web": "http://localhost:8000/authors/111/"
  },
  "comment": "Sick Olde English",
  "contentType": "text/markdown",
  "published": "2025-03-09T13:07:04+00:00",
  "id": "http://localhost:8000/api/authors/111/commented/aaa-bbb-ccc",
  "entry": "http://localhost:8000/api/authors/111/entries/249",
  "web": "http://localhost:8000/authors/111/entries/249/",
  "likes": {
    "type": "likes",
    "id": "http://localhost:8000/api/authors/111/commented/aaa-bbb-ccc/likes",
    "page_number": 1,
    "size": 50,
    "count": 0,
    "src": []
  }
}
```

#### Error Response (404)

```json
{
  "detail": "Not found."
}
```

---

### `POST /api/authors/{AUTHOR_SERIAL}/commented/`

**When to use:** To add a comment via the Commented API, by posting a comment object that contains an `entry` field (FQID).

**How to use:** Must be authenticated as `{AUTHOR_SERIAL}`. POST a comment object body.

#### Request Body

| Field | Type | Required | Purpose |
|-------|------|----------|---------|
| `type` | string | Yes | Must be `"comment"` |
| `comment` | string | Yes | Comment text |
| `contentType` | string | No | `text/plain` or `text/markdown` (default `text/plain`) |
| `entry` | string | Yes | Entry FQID being commented on |

#### Example Request

```http
POST /api/authors/111/commented/
Host: localhost:8000
Content-Type: application/json
Cookie: sessionid=...

{
  "type": "comment",
  "comment": "Nice post!",
  "contentType": "text/plain",
  "entry": "http://localhost:8000/api/authors/222/entries/249/"
}
```

#### Example Response (201 Created)

Returns the created comment object (same format as in comments list).

---

## Likes API

*(New in Part 2 — User Stories #48, #49, #50)*

### `GET /api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/likes/`

**When to use:** To get a paginated list of likes on an entry ("Who liked this entry?"). **User story #50:** See likes on public entries.

**How to use:** GET with optional `page` and `size`.

**Why use it:** To display who has liked an entry.

#### Example Request

```http
GET /api/authors/222/entries/249/likes/?page=1&size=50
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "likes",
  "id": "http://localhost:8000/api/authors/222/entries/249/likes",
  "page_number": 1,
  "size": 50,
  "count": 2,
  "src": [
    {
      "type": "like",
      "author": {
        "type": "author",
        "id": "http://localhost:8000/api/authors/111/",
        "host": "http://localhost:8000/api/",
        "displayName": "Greg Johnson",
        "github": "http://github.com/gjohnson",
        "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
        "web": "http://localhost:8000/authors/111/"
      },
      "published": "2025-03-09T13:07:04+00:00",
      "id": "http://localhost:8000/api/authors/111/liked/ccc-ddd-eee",
      "object": "http://localhost:8000/api/authors/222/entries/249"
    }
  ]
}
```

#### Like Object Fields

| Field | Type | Purpose |
|-------|------|---------|
| `type` | string | Always `"like"` |
| `author` | object | Author who made the like |
| `published` | string | ISO 8601 timestamp |
| `id` | string | FQID of the like |
| `object` | string | FQID of the liked thing (entry or comment) |

---

### `GET /api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/{COMMENT_FQID}/likes/`

**When to use:** To get a paginated list of likes on a specific comment ("Who liked this comment?"). **User story #49:** Like comments.

**How to use:** GET with optional `page` and `size`. `COMMENT_FQID` should be percent-encoded.

**Why use it:** To display who has liked a particular comment.

**Why not use it:** If you want likes on the entry itself, use the entry likes endpoint instead.

#### Query Parameters

| Parameter | Type | Default | Purpose |
|-----------|------|---------|---------|
| `page` | integer | 1 | Page number (1-based) |
| `size` | integer | 10 | Likes per page (1–100) |

#### Example Request

```http
GET /api/authors/222/entries/249/comments/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F111%2Fcommented%2Faaa-bbb-ccc/likes/?page=1&size=50
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "likes",
  "id": "http://localhost:8000/api/authors/222/entries/249/comments/aaa-bbb-ccc/likes",
  "page_number": 1,
  "size": 50,
  "count": 1,
  "src": [
    {
      "type": "like",
      "author": {
        "type": "author",
        "id": "http://localhost:8000/api/authors/333/",
        "host": "http://localhost:8000/api/",
        "displayName": "Tommy Wiseau",
        "github": "",
        "profileImage": "",
        "web": "http://localhost:8000/authors/333/"
      },
      "published": "2025-03-10T10:00:00+00:00",
      "id": "http://localhost:8000/api/authors/333/liked/eee-fff",
      "object": "http://localhost:8000/api/authors/222/entries/249/comments/aaa-bbb-ccc"
    }
  ]
}
```

#### Error Responses

| Status | Condition |
|--------|-----------|
| 404 | Entry not found, comment not found, deleted, or not visible |

---

## Liked API

*(New in Part 2)*

### `GET /api/authors/{AUTHOR_SERIAL}/liked/`

**When to use:** To get a paginated list of things an author has liked (both entry likes and comment likes, combined, sorted most recent first).

**How to use:** GET with optional `page` and `size`.

**Why use it:** To display an author's like activity.

#### Example Request

```http
GET /api/authors/111/liked/?page=1&size=10
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "liked",
  "id": "http://localhost:8000/api/authors/111/liked",
  "page_number": 1,
  "size": 10,
  "count": 3,
  "items": [
    {
      "type": "like",
      "author": {
        "type": "author",
        "id": "http://localhost:8000/api/authors/111/",
        "host": "http://localhost:8000/api/",
        "displayName": "Greg Johnson"
      },
      "published": "2025-03-09T14:00:00+00:00",
      "id": "http://localhost:8000/api/authors/111/liked/ccc-ddd",
      "object": "http://localhost:8000/api/authors/222/entries/249"
    }
  ]
}
```

---

### `GET /api/authors/{AUTHOR_SERIAL}/liked/{LIKE_SERIAL}/`

**When to use:** To retrieve a single like by the author. Works for both entry likes and comment likes.

**How to use:** Provide author UUID and like UUID in the path.

**Why use it:** To get the full details of a specific like when you have its serial, e.g. from a notification.

#### Example Request

```http
GET /api/authors/111/liked/ccc-ddd/
Host: localhost:8000
```

#### Example Response (200 OK)

```json
{
  "type": "like",
  "author": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/111/",
    "host": "http://localhost:8000/api/",
    "displayName": "Greg Johnson",
    "github": "http://github.com/gjohnson",
    "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
    "web": "http://localhost:8000/authors/111/"
  },
  "published": "2025-03-09T14:00:00+00:00",
  "id": "http://localhost:8000/api/authors/111/liked/ccc-ddd",
  "object": "http://localhost:8000/api/authors/222/entries/249"
}
```

#### Error Response (404)

```json
{
  "detail": "Not found."
}
```

---

## Inbox API

*(Part 2 — User story #8.5; Part 3 — US 8.8 authentication)*

### `GET /api/authors/{AUTHOR_SERIAL}/inbox/`

**When to use:** Supported for spec compliance. Requires authentication as the author or node admin.

**How to use:** GET request.

**Why use it:** The inbox is the mechanism by which nodes become aware of entries, likes, comments, and follow requests.

**Note:** Per the spec, the inbox is an API-only endpoint — there is no inbox UI. Items received via POST are integrated directly into the author's stream, and the GET endpoint returns the persisted payloads that have been delivered to that author.

#### Example Response (200 OK)

```json
{
  "type": "inbox",
  "author": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/222/",
    "host": "http://localhost:8000/api/",
    "displayName": "Lara Croft"
  },
  "items": [
    {
      "type": "follow",
      "actor": { "id": "http://localhost:8000/api/authors/111/" },
      "object": { "id": "http://localhost:8000/api/authors/222/" }
    }
  ]
}
```

---

### `POST /api/authors/{AUTHOR_SERIAL}/inbox/`

**When to use:** To send an object to an author's inbox. Accepts objects of type `follow`, `like`, `comment`, and `entry`.

**How to use:** POST a JSON body with a `type` field. This is the primary mechanism for inter-node communication. **Part 3 (US 8.8):** Remote nodes must provide valid HTTP Basic Auth credentials (see [Node-to-Node Authentication](#node-to-node-authentication)). Local logged-in users can also POST via session auth.

**Why use it:** All actions from authors are routed through the inbox — follows, likes, comments, and entries are delivered this way.

#### Accepted Types

| Type | Required Fields | Description |
|------|----------------|-------------|
| `follow` | `actor` (author object with `id`), `object` (author object with `id`) | Creates a pending follow request |
| `like` | `author` (author object with `id`), `object` (entry FQID string) | Records a like on the entry |
| `comment` | `author` (author object with `id`), `comment` (string), `entry` (entry FQID string) | Creates a comment on the entry |
| `entry` | — | Acknowledges receipt (placeholder for Part 3+) |

#### Example: Sending a Follow Request

```http
POST /api/authors/222/inbox/
Host: localhost:8000
Content-Type: application/json

{
  "type": "follow",
  "summary": "Greg wants to follow Lara",
  "actor": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/111/",
    "displayName": "Greg Johnson"
  },
  "object": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/222/",
    "displayName": "Lara Croft"
  }
}
```

#### Response (201 Created — follow)

```json
{
  "type": "follow",
  "summary": "Greg Johnson wants to follow Lara Croft",
  "actor": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/111/",
    "host": "http://localhost:8000/api/",
    "displayName": "Greg Johnson",
    "github": "http://github.com/gjohnson",
    "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
    "web": "http://localhost:8000/authors/111/"
  },
  "object": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/222/",
    "host": "http://localhost:8000/api/",
    "displayName": "Lara Croft",
    "github": "http://github.com/laracroft",
    "profileImage": "https://i.imgur.com/k7XVwpB.jpeg",
    "web": "http://localhost:8000/authors/222/"
  }
}
```

---

#### Example: Sending a Like

```http
POST /api/authors/222/inbox/
Host: localhost:8000
Content-Type: application/json

{
  "type": "like",
  "author": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/111/",
    "displayName": "Greg Johnson"
  },
  "object": "http://localhost:8000/api/authors/222/entries/249/"
}
```

#### Response (201 Created — like)

```json
{
  "detail": "Like received."
}
```

---

#### Example: Sending a Comment

```http
POST /api/authors/222/inbox/
Host: localhost:8000
Content-Type: application/json

{
  "type": "comment",
  "author": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/111/",
    "displayName": "Greg Johnson"
  },
  "comment": "Sick Olde English",
  "contentType": "text/markdown",
  "entry": "http://localhost:8000/api/authors/222/entries/249/"
}
```

#### Response (201 Created — comment)

Returns the created comment object (same format as in the Comments API).

---

#### Example: Sending an Entry

```http
POST /api/authors/222/inbox/
Host: localhost:8000
Content-Type: application/json

{
  "type": "entry",
  "id": "http://localhost:8000/api/authors/111/entries/300/",
  "title": "A new public entry",
  "content": "Hello world!",
  "contentType": "text/plain",
  "visibility": "PUBLIC",
  "author": {
    "type": "author",
    "id": "http://localhost:8000/api/authors/111/",
    "displayName": "Greg Johnson"
  }
}
```

#### Response (201 Created — entry)

```json
{
  "detail": "Entry received."
}
```

---

#### Error Responses

| Status | Condition |
|--------|-----------|
| 401 | No authentication provided, or invalid node credentials (US 8.8) |
| 400 | Invalid JSON, unknown `type`, missing required fields, cannot follow yourself |
| 404 | Referenced author or entry not found |

---

## FQID-Based Lookups

*(New in Part 2)*

These endpoints allow looking up objects by their fully-qualified ID (full URL). This is important for interoperability — remote nodes identify objects by their full URL, not internal serial numbers.

### `GET /api/entries/{ENTRY_FQID}/`

**When to use:** To retrieve an entry by its full URL (FQID) rather than the author-serial/entry-serial pair.

**How to use:** `ENTRY_FQID` is the full URL of the entry. Same visibility rules as the serial-based `GET /api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/` endpoint.

**Why use it:** Remote nodes and clients that only know an entry's full URL can fetch it without needing to extract the author serial separately.

**Why not use it:** If you already have the author serial and entry serial, use the serial-based endpoint instead.

#### Example Request

```http
GET /api/entries/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F222%2Fentries%2F249%2F/
Host: localhost:8000
```

#### Example Response (200 OK)

Returns a full entry object with embedded comments and likes (same format as serial-based `GET /api/authors/{id}/entries/{eid}/`).

#### Error Response (404)

```json
{
  "detail": "Not found."
}
```

---

### `GET /api/entries/{ENTRY_FQID}/image/`

**When to use:** To retrieve the binary image of an entry by its FQID.

**How to use:** Same as serial-based image endpoint. Returns raw image bytes. Returns 404 if the entry is not an image.

**Why use it:** Allows `<img>` tags in CommonMark entries to reference images using the full FQID URL.

#### Example Request

```http
GET /api/entries/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F222%2Fentries%2Fabc123%2F/image/
Host: localhost:8000
```

#### Example Response (200 OK)

- **Content-Type:** `image/png`, `image/jpeg`, or `application/octet-stream`
- **Body:** Raw binary image data

---

### `GET /api/entries/{ENTRY_FQID}/comments/`

**When to use:** To list comments on an entry looked up by FQID. Paginated.

**How to use:** GET with optional `page` and `size` query parameters. Same pagination as other list endpoints.

**Why use it:** Useful when you have the entry's full URL from a remote node and want to fetch its comments.

#### Example Request

```http
GET /api/entries/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F222%2Fentries%2F249%2F/comments/?page=1&size=5
Host: localhost:8000
```

#### Example Response (200 OK)

Returns a comments object (same format as `GET /api/authors/{id}/entries/{eid}/comments/`).

---

### `GET /api/entries/{ENTRY_FQID}/likes/`

**When to use:** To list likes on an entry looked up by FQID. Paginated.

**How to use:** GET with optional `page` and `size` query parameters.

**Why use it:** Useful when you have the entry's full URL and want to fetch its likes.

#### Example Request

```http
GET /api/entries/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F222%2Fentries%2F249%2F/likes/?page=1&size=50
Host: localhost:8000
```

#### Example Response (200 OK)

Returns a likes object (same format as `GET /api/authors/{id}/entries/{eid}/likes/`).

---

### `GET /api/commented/{COMMENT_FQID}/`

**When to use:** To retrieve a single comment by its fully-qualified ID.

**How to use:** `COMMENT_FQID` is the full URL of the comment.

**Why use it:** When another node sends you a comment and you need to look it up by its full URL.

#### Example Request

```http
GET /api/commented/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F111%2Fcommented%2Faaa-bbb%2F/
Host: localhost:8000
```

#### Example Response (200 OK)

Returns a single comment object (same format as `GET /api/authors/{id}/commented/{cid}/`).

#### Error Response (404)

```json
{
  "detail": "Not found."
}
```

---

### `GET /api/liked/{LIKE_FQID}/`

**When to use:** To retrieve a single like by its fully-qualified ID. Works for both entry likes and comment likes.

**How to use:** `LIKE_FQID` is the full URL of the like.

**Why use it:** When another node sends you a like and you need to look it up by its full URL.

#### Example Request

```http
GET /api/liked/http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F111%2Fliked%2Fccc-ddd%2F/
Host: localhost:8000
```

#### Example Response (200 OK)

Returns a single like object (same format as `GET /api/authors/{id}/liked/{lid}/`).

#### Error Response (404)

```json
{
  "detail": "Not found."
}
```

---

## Node-to-Node Authentication

*(New in Part 3 — User Stories US 8.8, US 8.9)*

SocialDistribution uses **HTTP Basic Auth** for all node-to-node communication. There are two directions of authentication:

### Inbound Authentication (US 8.8)

When a remote node calls **our** API (e.g. to POST to an inbox), it must provide HTTP Basic Auth credentials that match a registered `Node` record:

| Field | Purpose |
|-------|---------|
| `Node.our_username` | Username the remote node uses when calling our API |
| `Node.our_password` | Password the remote node uses when calling our API |
| `Node.is_active` | Must be `True` — inactive nodes are rejected |

The custom `NodeBasicAuthentication` class (`api/authentication.py`) intercepts the `Authorization: Basic ...` header, decodes the credentials, and looks up a matching active `Node`. If no match is found, the request falls through to other authenticators (session auth, standard Django Basic Auth).

**Authentication chain** (configured in `settings.py`):

1. `SessionAuthentication` — for logged-in local users (web UI, browsable API)
2. `NodeBasicAuthentication` — for remote nodes (matches against `Node.our_username`/`our_password`)
3. `BasicAuthentication` — for Django user accounts via HTTP Basic Auth (e.g. testing with `curl -u`)

#### Example: Remote node calling our inbox

```http
POST /api/authors/222/inbox/
Host: our-node.herokuapp.com
Authorization: Basic bm9kZTI6c2VjcmV0cGFzcw==
Content-Type: application/json

{
  "type": "follow",
  "actor": { "type": "author", "id": "http://remote-node.com/api/authors/111/" },
  "object": { "type": "author", "id": "http://our-node.herokuapp.com/api/authors/222/" }
}
```

Where `bm9kZTI6c2VjcmV0cGFzcw==` is the Base64 encoding of `node2:secretpass` (the credentials we gave the remote node).

#### Rejection Behavior

| Scenario | HTTP Status |
|----------|-------------|
| No `Authorization` header, no session cookie | 401 |
| Invalid Basic Auth credentials (no matching active Node) | 401 or 403 |
| Credentials match an **inactive** node | 401 |
| Valid node credentials | 200/201 (request proceeds) |

### Outbound Authentication (US 8.9)

When **our** node calls a remote node's API (e.g. to send a follow request or deliver an entry), we use HTTP Basic Auth with the credentials stored in the `Node` model:

| Field | Purpose |
|-------|---------|
| `Node.username` | Username our node uses when calling the remote API |
| `Node.password` | Password our node uses when calling the remote API |

All outbound requests go through `_make_request()` in `api/remote.py`, which passes `auth=(node.username, node.password)` to the `requests` library. No Bearer tokens or custom headers are used — strictly HTTP Basic Auth per the spec.

---

## Remote Node Communication

*(New in Part 3 — User Stories US 6.2, US 8.4)*

### Node Model

Each remote node is represented by a `Node` record in the database with the following fields:

| Field | Type | Purpose |
|-------|------|---------|
| `host` | URL | Base API URL (e.g. `https://other-node.herokuapp.com/api/`) |
| `display_name` | string | Human-readable name for the admin panel |
| `username` | string | Outbound credentials — username for calling the remote API |
| `password` | string | Outbound credentials — password for calling the remote API |
| `our_username` | string | Inbound credentials — username the remote node uses to call us |
| `our_password` | string | Inbound credentials — password the remote node uses to call us |
| `is_active` | boolean | Whether the node connection is active |

### Remote Author Discovery (US 6.2)

Authors on connected remote nodes can be browsed at `/remote-authors/` in the web UI. This page:

1. Fetches authors from all active remote nodes via `GET {node.host}/authors/?size=100`
2. Creates/updates local `Author` stubs with `remote_fqid` pointing to the canonical ID on the remote node
3. Shows follow status for each remote author

### Follow Remote Authors (US 6.2)

When a local user follows a remote author:

1. A `FollowRequest` is created locally (actor = local author, object = remote author stub)
2. A follow object is POSTed to the remote author's inbox: `POST {remote_author_fqid}/inbox/`
3. The remote node's admin approves the follow request on their end

### Remote Author Entries in Stream (US 6.2)

When a local user's stream is loaded, remote entries are read from the local database after they have been delivered through inbox POST and stored with `remote_fqid` set. Public remote entries are visible node-wide once known; remote unlisted and friends-only entries are shown only to local authors whose inbox actually received them.

---

## Entry Distribution

*(New in Part 3 — User Stories US 2.2, US 2.4, US 2.10, US 5.2)*

### Creating Entries (US 2.2)

When a local author creates an entry, the node automatically distributes it to all **remote** followers (local followers already see it via their stream query):

- **PUBLIC / UNLISTED entries** → sent to **all** remote followers' inboxes
- **FRIENDS-only entries** → sent only to **mutual followers** (friends) who are remote
- **DELETED entries** → not distributed via this path

Distribution is implemented in `send_entry_to_followers()` in `api/remote.py`.

### Editing Entries (US 2.4)

When a local author edits an entry, the updated version is re-sent to all remote followers/friends (same distribution rules as creation).

### Deleting Entries (US 2.10)

When a local author deletes an entry, the node re-sends the entry with `visibility: "DELETED"` to all remote inboxes that originally received it, so remote nodes can remove it from their local copies.

### Image Entry Distribution (US 5.2)

Image entries (content types `image/png;base64`, `image/jpeg;base64`, `application/base64`) are distributed to remote followers the same way as text entries — the base64 content is included in the entry object POSTed to inboxes.

---

## Admin Node Management

*(New in Part 3 — User Stories US 8.4, US 8.6, US 8.7)*

The custom admin panel at `/admin-panel/` provides a web interface for managing remote node connections. Only staff users (node admins) can access these pages.

### Admin Panel Endpoints (Web UI)

| URL | Method | Description |
|-----|--------|-------------|
| `/admin-panel/` | GET | Dashboard with summary statistics |
| `/admin-panel/nodes/` | GET | List all registered remote nodes |
| `/admin-panel/nodes/add/` | GET, POST | Add a new remote node (US 8.6) |
| `/admin-panel/nodes/{id}/edit/` | GET, POST | Edit or deactivate/delete a node (US 8.7) |
| `/admin-panel/nodes/test/` | POST | AJAX endpoint to test remote node connectivity (US 8.4) |
| `/admin-panel/authors/` | GET | List all authors with search |
| `/admin-panel/authors/{id}/edit/` | GET, POST | Edit or delete an author (US 8.2) |
| `/admin-panel/authors/{id}/toggle-active/` | POST | Activate/deactivate a user account (US 8.3) |

### Adding a Node (US 8.4, US 8.6)

To connect to a remote node:

1. Go to `/admin-panel/nodes/add/`
2. Enter the remote node's **host URL** (e.g. `https://other-node.herokuapp.com/api/`)
3. Enter the **outbound credentials** (username/password our node uses to call them)
4. Optionally enter **inbound credentials** (username/password they use to call us)
5. The form auto-tests the connection before saving

### Removing a Node (US 8.7)

Node admins can deactivate or delete nodes from `/admin-panel/nodes/{id}/edit/`. Deactivating a node immediately prevents it from authenticating inbound requests and stops outbound communication.

### FQID Resolution (US 8.16)

Remote API objects are identified by their fully-qualified IDs (FQIDs). When receiving objects via inbox POST, the node resolves authors, entries, comments, and likes using their FQID to find or create local records. This ensures interoperability between nodes that may use different internal ID formats.

---

## Pagination

All paginated endpoints use 1-based indexing:

| Parameter | Type | Purpose |
|-----------|------|---------|
| `page` | integer | Page number (first page is 1) |
| `size` | integer | Items per page (typically 1–100) |

**Example:** Page 4 with 40 items per page:
```
GET /api/authors/?page=4&size=40
```

---

## User Stories Covered (Part 1)

| ID | User Story |
|----|------------|
| #1 | Consistent identity per node |
| #2 | Node admin hosts multiple authors |
| #3 | Public page with profile information |
| #5 | Profile page shows public entries (most recent first) |
| #6 | Edit profile: name, description, picture, GitHub |
| #7 | Web browser to manage profile |
| #8 | Make entries |
| #10 | Edit entries locally |
| #12 | Entries in CommonMark |
| #13 | Entries in plain text |
| #14 | Entries can be images |
| #16 | Delete entries locally |
| #18 | Web browser to manage entries |
| #19 | Other authors cannot modify my entries |
| #20 | Stream shows entries I should know about |
| #25 | Stream sorted most recent first |
| #26 | Make entries "public" so everyone can see them |
| #27 | Unlisted entries |
| #28 | Friends-only entries |
| #29 | Friends see friends-only entries in stream |
| #30 | Followers see unlisted and public entries in stream |
| #31 | Everyone sees public entries in stream |
| #32 | Everyone can see public/unlisted entries with link |
| #33 | Only friends see friends-only entries and images |
| #34 | Only node admin sees deleted entries |
| #35 | Author's entries visible to them until deleted |
| #36 | Shareable link to public/unlisted entry |
| #38 | Public timeline |
| #39 | Follow local authors |
| #41 | Approve or deny follow requests |
| #42 | Know if you have follow requests |
| #43 | Unfollow authors |
| #44 | Friends (mutual follow) |

---

## User Stories Covered (Part 2)

| ID | User Story | API / Code |
|----|------------|------------|
| #15 | CommonMark entries can link to images | Image entries via `GET .../image/`; markdown rendering |
| #45 | Unfriend by unfollowing | `DELETE /api/authors/{id}/following/{fqid}/` |
| #46 | Node knows about followers, following, friends | Friends API, Following API, Followers API |
| #47 | Comment on entries I can access | `POST .../entries/{eid}/comments/`; Inbox POST comment |
| #48 | Like entries I can access | Inbox POST like |
| #49 | Like comments I can access | CommentLike model; `GET .../comments/{fqid}/likes/` |
| #50 | See likes on public entries | Embedded likes in entry objects; `GET .../entries/{eid}/likes/` |
| #51 | Friends-only comments visible only to friends | Comment visibility filtering in `entry_comments_list` |
| #52 | Admin can host images on node | Image entries via API |
| #53 | Admin can add, modify, delete authors | Django admin panel |
| #54 | Signup with admin approval | Signup flow with approval |
| #62 | Well-indexed relational database | PostgreSQL (prod) / SQLite (dev); indexed models |
| #63 | No arrays in database fields | Normalized schema with FK relations |
| #64 | Single frontend+backend server | Django serves everything |
| #65 | Deleted entries stay in database | Soft-delete (`visibility=DELETED`) |
| #66 | UI only communicates with own node | No cross-origin requests |

---

## User Stories Covered (Part 3)

| ID | User Story | API / Code |
|----|------------|------------|
| US 2.2 | As an author, entries I create are sent to remote followers | `send_entry_to_followers()` in `api/remote.py`; inbox POST entry handling |
| US 2.4 | As an author, entries I edit are re-sent to remote followers | `send_entry_to_followers()` called on PUT in `author_entry_detail` |
| US 2.10 | As an author, deleted entries are re-sent so remote nodes remove them | `send_deleted_entry_to_followers()` in `api/remote.py` |
| US 5.2 | As a node admin, I want to push images to users on other nodes | Image entries distributed via `send_entry_to_followers()` |
| US 6.2 | As an author, I want to follow remote authors and see their entries | `api/remote.py`; remote author stubs; inbox follow delivery; stream fetch |
| US 8.4 | As a node admin, I want to connect to remote nodes | Admin panel `/admin-panel/nodes/add/`; `_test_remote_connection()` |
| US 8.5 | As a node admin, I want a RESTful interface for inter-node operations | `POST /api/authors/{id}/inbox/` accepts follow, like, comment, entry |
| US 8.6 | As a node admin, I want to add nodes to share with | Admin panel node management; `Node` model |
| US 8.7 | As a node admin, I want to remove nodes and stop sharing | Admin panel node edit/delete/deactivate |
| US 8.8 | As a node admin, I can prevent unauthenticated nodes from connecting | `NodeBasicAuthentication`; inbox POST requires valid credentials |
| US 8.9 | As a node admin, node-to-node connections use HTTP Basic Auth | `_make_request()` uses `auth=(username, password)`; no tokens |
| US 8.10 | Disable node-to-node interfaces for bad connections | `Node.is_active` flag; admin panel toggle; blocks inbound auth + outbound requests |
| US 8.16 | Remote API objects must be identified by their FQID | FQID resolution in inbox handlers; `remote_fqid` fields on models |

---

## User Stories Covered (Part 4)

Part 4 extends Part 3 by federating with 3 external teams. All node-to-node communication uses HTTP Basic Auth. Connected nodes:

| Team | Node URL |
|------|----------|
| Goldenrod | `https://project-goldenrod-14cd0545de04.herokuapp.com/api/` |
| Slategrey | `https://socialdis-e38af8bf27a5.herokuapp.com/api/` |
| Turquoise | `https://socialdistribution-swayam-efe67e3b995d.herokuapp.com/api/` |

| ID | User Story | Status | Notes |
|----|------------|--------|-------|
| US 2.2 | Send new entries to remote followers | Done | Verified with Goldenrod |
| US 2.3 | Re-send edited entries to remote followers | Done | `send_entry_to_followers()` called on PUT |
| US 2.5 | Re-send deleted entries to remote followers | Done | `send_deleted_entry_to_followers()` called on DELETE |
| US 5.2 | Push images to users on other nodes | Done | Base64 image entries distributed via same path |
| US 6.2 | Follow remote authors across all 3 federated nodes | Done | Follow requests delivered to remote inboxes |
| US 7.x | Likes/comments forwarded to remote entry author's inbox | Done | Re-broadcast to all remote followers |
| US 8.4 | Connect to remote nodes via URL, username, password | Done | Admin panel `/admin-panel/nodes/` |
| US 8.6 | Add nodes to share with | Done | 3 nodes added and active |
| US 8.7 | Remove nodes and stop sharing | Done | Deactivate/delete via admin panel |
| US 8.8 | Prevent nodes without valid credentials from connecting | Done | `NodeBasicAuthentication` in `api/authentication.py` |
| US 8.9 | Node-to-node HTTP Basic Auth | Done | Outbound via `_make_request()`; inbound via `NodeBasicAuthentication` |
| US 8.10 | Disable bad node connections | Done | `Node.is_active` flag; toggled from admin panel |
| US 8.16 | All remote objects identified by FQID | Done | `remote_fqid` on all models; FQID resolution endpoints |

---

## Validation: User Stories vs Code

This section maps all closed issues (Part 1 + Part 2 + Part 3) from GitHub to the implementation.

### Identity (#1–#7)

| Issue | US | User Story | Code Location |
|-------|-----|------------|---------------|
| #1 | 1.1 | Consistent identity per node | `api/utils.py` build_author_obj, build_entry_obj; UUID primary keys |
| #2 | 1.2 | Node admin hosts multiple authors | `socialdistribution/views.py` signup; admin; multiple authors |
| #3 | 1.3 | Public page with profile information | `api/views_web.py` profile_view; `/authors/{id}/` |
| #4 | 1.4 | GitHub activity → public entries | `api/github_import.py`; `import_github` view; `web_import_github` |
| #5 | 1.5 | Profile shows public entries (most recent first) | `api/views_web.py` profile_view entries; `order_by("-published")` |
| #6 | 1.6 | Edit profile: name, description, picture, GitHub | `profile_edit`; `PUT /api/authors/{id}/` |
| #7 | 1.7 | Web browser to manage profile | `profile_edit`; `UserStory7ProfileManagementTests` |

### Posting (#8, #10, #12–#16, #18, #19)

| Issue | US | User Story | Code Location |
|-------|-----|------------|---------------|
| #8 | 2.1 | Make entries | `author_entries_list` POST; `entry_create`; `UserStory8MakeEntriesTests` |
| #10 | 2.3 | Edit entries locally | `author_entry_detail` PUT; `entry_edit`; `UserStory10EditEntriesTests` |
| #12 | 2.5 | CommonMark entries | `contentType: text/markdown`; `UserStory12And13ContentTypeTests` |
| #13 | 2.6 | Plain text entries | `contentType: text/plain`; `UserStory12And13ContentTypeTests` |
| #14 | 2.7 | Image entries | `entry_image`; base64 content types; `UserStory14ImageEntriesTests` |
| #15 | 2.8 | CommonMark entries link to images | Image entries serve via `/image/` URL; markdown `<img>` |
| #16 | 2.9 | Delete entries locally | `author_entry_detail` DELETE; `entry_delete`; `UserStory2_9DeleteEntryTests` |
| #18 | 2.11 | Web browser to manage entries | `entry_create`, `entry_edit`, `entry_delete`; `UserStory2_11WebBrowserEntryManagementTests` |
| #19 | 2.12 | Other authors cannot modify my entries | `_reject_non_author_modification`; `UserStory2_12OtherAuthorsCannotModifyEntriesTests` |

### Reading (#20, #25)

| Issue | US | User Story | Code Location |
|-------|-----|------------|---------------|
| #20 | 3.1 | Stream shows entries I should know about | `api/views.py` stream(); `api/views_web.py` my_stream() |
| #25 | 3.2 | Stream sorted most recent first | `order_by("-published")` in stream views |

### Visibility (#26–#35)

| Issue | US | User Story | Code Location |
|-------|-----|------------|---------------|
| #26 | 4.1 | Public entries | `VISIBILITY_PUBLIC`; default; stream Q filter |
| #27 | 4.2 | Unlisted entries | `UserStory4_2UnlistedEntriesTests`; stream/entry logic |
| #28 | 4.3 | Friends-only entries | `UserStory4_3FriendsOnlyEntriesTests`; `are_friends()` |
| #29 | 4.4 | Friends see friends-only, unlisted, public in stream | `UserStory4_4FriendsStreamTests`; stream Q filter |
| #30 | 4.5 | Followers see unlisted and public in stream | `api/views.py:287` Q(UNLISTED, author_id__in=following_ids) |
| #31 | 4.6 | Everyone sees public in stream | `api/views.py:286` Q(visibility=PUBLIC) |
| #32 | 4.7 | Everyone can see public/unlisted with link | `entry_detail`; `author_entry_detail` |
| #33 | 4.8 | Only friends see friends-only entries and images | `are_friends()` in entry_detail; `entry_image` |
| #34 | 4.9 | Only node admin sees deleted entries | `is_staff` check in entry views |
| #35 | 4.10 | Author's entries visible to them until deleted | `author_entries_list` when requester is author |

### Sharing (#36, #38)

| Issue | US | User Story | Code Location |
|-------|-----|------------|---------------|
| #36 | 5.1 | Shareable link to public/unlisted entry | `entry_detail`; `UserStory5_1ShareableLinkTests` |
| #38 | 5.3 | Browse public entries of everyone | `public_timeline`; `UserStory5_3PublicTimelineTests` |

### Following/Friends (#39, #41–#46)

| Issue | US | User Story | Code Location |
|-------|-----|------------|---------------|
| #39 | 6.1 | Follow local authors | `following_detail` PUT; `follow_toggle`; `UserStory6_1FollowLocalAuthorsTests` |
| #41 | 6.3 | Approve or deny follow requests | `follower_detail` PUT/DELETE; `UserStory6_3FollowApprovalTests` |
| #42 | 6.4 | Know if you have follow requests | `follow_requests_list`; `follow_requests_view`; `UserStory6_4FollowRequestNotificationTests` |
| #43 | 6.5 | Unfollow authors | `following_detail` DELETE; `UserStory6_5UnfollowTests` |
| #44 | 6.6 | Friends (mutual follow) | `are_friends()`; `UserStory6_6FriendsTests` |
| #45 | 6.7 | Unfriend by unfollowing | `following_detail` DELETE removes follow; friendship breaks |
| #46 | 6.8 | Node knows followers, following, friends | `friends_list`, `friends_detail`, `following_list`, `followers_list` |

### Comments/Likes (#47–#51)

| Issue | US | User Story | Code Location |
|-------|-----|------------|---------------|
| #47 | 7.1 | Comment on entries I can access | `entry_comments_list` POST; `inbox_post` comment |
| #48 | 7.2 | Like entries I can access | `inbox_post` like; `Like` model |
| #49 | 7.3 | Like comments I can access | `CommentLike` model; `comment_likes_list` |
| #50 | 7.4 | See likes on public entries | `entry_likes_list`; embedded `likes` in entry objects |
| #51 | 7.5 | Friends-only comments visible only to friends | Comment filtering in `entry_comments_list` |

### Node Management (#52–#54, #62–#66)

| Issue | US | User Story | Code Location |
|-------|-----|------------|---------------|
| #52 | 8.1 | Admin can host images on node | Image entries; `entry_image` view |
| #53 | 8.2 | Admin can add, modify, delete authors | Custom admin panel; `admin_author_edit` |
| #54 | 8.3 | Signup with admin approval | `views_web.py` signup; `is_active` flag; `admin_toggle_active` |
| #62 | 8.11 | Well-indexed relational database | `api/models.py` indexes; PostgreSQL/SQLite |
| #63 | 8.12 | No arrays in database fields | Normalized schema; FK relations |
| #64 | 8.13 | Single frontend+backend server | Django serves all (whitenoise for static) |
| #65 | 8.14 | Deleted entries stay in database | Soft-delete: `visibility=DELETED` |
| #66 | 8.15 | UI only communicates with own node | No cross-origin API calls |

### Part 3: Distribution & Inter-Node

| US | User Story | Code Location |
|----|------------|---------------|
| 2.2 | Entries I create are sent to remote followers | `send_entry_to_followers()` in `api/remote.py`; called after POST/create |
| 2.4 | Entries I edit are re-sent to remote followers | `send_entry_to_followers()` called after PUT in `author_entry_detail` |
| 2.10 | Deleted entries re-sent so remote nodes remove them | `send_deleted_entry_to_followers()` in `api/remote.py` |
| 5.2 | Push images to users on other nodes | Image entries distributed via `send_entry_to_followers()` |
| 6.2 | Follow remote authors and see their entries | `api/remote.py`; remote author stubs; `remote_authors_view` |
| 8.4 | Connect to remote nodes | `admin_node_add`; `_test_remote_connection()`; `admin_node_test` |
| 8.5 | RESTful interface for inter-node operations | `inbox_post` accepts follow, like, comment, entry |
| 8.6 | Add nodes to share with | `admin_node_add`; `Node` model; admin panel |
| 8.7 | Remove nodes and stop sharing | `admin_node_edit` with deactivate/delete; `Node.is_active` |
| 8.8 | Prevent unauthenticated nodes from connecting | `NodeBasicAuthentication` in `api/authentication.py` |
| 8.9 | Node-to-node connections use HTTP Basic Auth | `_make_request()` uses `auth=(username, password)` |
| 8.10 | Disable node-to-node interfaces for bad connections | `Node.is_active` toggle in `admin_node_edit`; blocks auth + outbound |
| 8.16 | Remote API objects identified by FQID | FQID resolution in inbox handlers; `remote_fqid` on models |

---

## Complete Endpoint Summary

Quick-reference table of all implemented API endpoints.

| # | Method | Endpoint | Description | Auth Required |
|---|--------|----------|-------------|---------------|
| 1 | GET | `/api/authors/` | List all authors (paginated) | No |
| 2 | GET | `/api/authors/{AUTHOR_SERIAL}/` | Get single author profile | No |
| 3 | PUT | `/api/authors/{AUTHOR_SERIAL}/` | Update own profile | Session (owner) |
| 4 | GET | `/api/authors/{AUTHOR_SERIAL}/entries/` | List author's entries (paginated) | No |
| 5 | POST | `/api/authors/{AUTHOR_SERIAL}/entries/` | Create new entry | Session (owner) |
| 6 | GET | `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/` | Get single entry | No (visibility rules) |
| 7 | PUT | `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/` | Update entry | Session (owner) |
| 8 | DELETE | `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/` | Soft-delete entry | Session (owner) |
| 9 | GET | `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/image/` | Get entry as binary image | No (visibility rules) |
| 10 | GET | `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/` | List comments on entry | No (visibility rules) |
| 11 | POST | `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/` | Add comment on entry | Session |
| 12 | GET | `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/{FQID}/` | Get single comment | No |
| 13 | GET | `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/comments/{FQID}/likes/` | List likes on comment | No |
| 14 | GET | `/api/authors/{AUTHOR_SERIAL}/entries/{ENTRY_SERIAL}/likes/` | List likes on entry | No |
| 15 | GET | `/api/authors/{AUTHOR_SERIAL}/commented/` | List comments by author | No |
| 16 | GET | `/api/authors/{AUTHOR_SERIAL}/commented/{COMMENT_SERIAL}/` | Get single comment by author | No |
| 17 | POST | `/api/authors/{AUTHOR_SERIAL}/commented/` | Add comment via Commented API | Session (owner) |
| 18 | GET | `/api/authors/{AUTHOR_SERIAL}/liked/` | List things author liked | No |
| 19 | GET | `/api/authors/{AUTHOR_SERIAL}/liked/{LIKE_SERIAL}/` | Get single like by author | No |
| 20 | GET | `/api/authors/{AUTHOR_SERIAL}/following/` | List authors being followed | No |
| 21 | GET | `/api/authors/{AUTHOR_SERIAL}/following/{FQID}` | Check if following | No |
| 22 | PUT | `/api/authors/{AUTHOR_SERIAL}/following/{FQID}` | Follow an author | Session (owner) |
| 23 | DELETE | `/api/authors/{AUTHOR_SERIAL}/following/{FQID}` | Unfollow an author | Session (owner) |
| 24 | GET | `/api/authors/{AUTHOR_SERIAL}/followers/` | List followers | No |
| 25 | GET | `/api/authors/{AUTHOR_SERIAL}/followers/{FQID}` | Check if follower | No |
| 26 | PUT | `/api/authors/{AUTHOR_SERIAL}/followers/{FQID}` | Accept follow request | Session (owner) |
| 27 | DELETE | `/api/authors/{AUTHOR_SERIAL}/followers/{FQID}` | Deny request / remove follower | Session (owner) |
| 28 | GET | `/api/authors/{AUTHOR_SERIAL}/friends/` | List friends | No |
| 29 | GET | `/api/authors/{AUTHOR_SERIAL}/friends/{FQID}/` | Check if friends | No |
| 30 | GET | `/api/authors/{AUTHOR_SERIAL}/follow_requests/` | List pending follow requests | Session (owner) |
| 31 | GET | `/api/authors/{AUTHOR_SERIAL}/inbox/` | List inbox items | Session (owner/admin) |
| 32 | POST | `/api/authors/{AUTHOR_SERIAL}/inbox/` | Send object to inbox | **Node Basic Auth** or Session |
| 33 | GET | `/api/stream/` | Personal stream (auth required) | Session |
| 34 | GET | `/api/entries/{ENTRY_FQID}/` | Get entry by FQID | No (visibility rules) |
| 35 | GET | `/api/entries/{ENTRY_FQID}/image/` | Get entry image by FQID | No (visibility rules) |
| 36 | GET | `/api/entries/{ENTRY_FQID}/comments/` | List comments by entry FQID | No (visibility rules) |
| 37 | GET | `/api/entries/{ENTRY_FQID}/likes/` | List likes by entry FQID | No (visibility rules) |
| 38 | GET | `/api/commented/{COMMENT_FQID}/` | Get comment by FQID | No |
| 39 | GET | `/api/liked/{LIKE_FQID}/` | Get like by FQID | No |
