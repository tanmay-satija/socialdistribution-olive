# SocialDistribution API Documentation

**CMPUT 404 - Project Part 1**

This document describes the REST API for SocialDistribution, a distributed social networking platform. It covers the endpoints implemented for Part 1 (Halfway Prototype).

**Validated on `main` branch :** All user stories listed in [Validation: User Stories vs Code](#validation-user-stories-vs-code) have been verified as implemented in code (not just closed as issues).

---

## Service Information

| Property | Value |
|----------|-------|
| **Base URL** | `http://localhost:8000` (local) or your Heroku app URL |
| **API Prefix** | `/api/` |
| **Authentication** | Session-based (Django auth). Log in via `POST /login/`; log out via `POST /logout/` (web UI provides forms). |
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
10. [Pagination](#pagination)
11. [User Stories Covered](#user-stories-covered)
12. [Validation: User Stories vs Code](#validation-user-stories-vs-code)

---

## Authors API

### `GET /api/authors/`

**When to use:** To retrieve a paginated list of all author profiles on the node. Use this when building an authors directory, public timeline, or when a client needs to discover authors.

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
        "web": "http://localhost:8000/api/authors/0192019f-b832-74b2-b2c4-f7aadc972cb2/entries/249/",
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
| **US 3.1** | As an author, I want a "stream" which shows all the entries I should know about, so I don't have to switch between different pages. | Stream includes: (i) all PUBLIC entries on the node, (ii) UNLISTED entries from authors you follow, (iii) FRIENDS-only entries from friends. DELETED entries excluded. |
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

| Visibility | Who can see | API |
|------------|-------------|-----|
| **PUBLIC** | Everyone (stream + link) | Default. No filter. |
| **UNLISTED** | Followers (stream) + anyone with link | Entry detail allows unauthenticated. |
| **FRIENDS** | Friends only (stream + link) | `are_friends()` check. |
| **DELETED** | Node admin only | `is_staff` check; 404 for others. |

---

## Following API

### `GET /api/authors/{AUTHOR_SERIAL}/following/`

**When to use:** To list authors that `AUTHOR_SERIAL` is following. **User story #6.1:** Follow local authors.

**How to use:** GET with optional `page` and `size`.

#### Example Response (200 OK)

```json
{
  "type": "authors",
  "authors": [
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

**When to use:** To check if `AUTHOR_SERIAL` follows `FOREIGN_AUTHOR_FQID`. Returns 200 if following, 404 if not.

**How to use:** `FOREIGN_AUTHOR_FQID` must be percent-encoded, e.g. `http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauthors%2F222%2F`.

---

### `PUT /api/authors/{AUTHOR_SERIAL}/following/{FOREIGN_AUTHOR_FQID}`

**When to use:** To follow another author. **User story #6.1:** Follow local authors. Creates a follow request if the target requires approval. **Requires authentication as AUTHOR_SERIAL.**

**How to use:** PUT with percent-encoded foreign author FQID.

**Why use it:** Authors follow others to see their entries in their stream.

#### Example Response (200 OK)

```json
{
  "type": "follow",
  "summary": "Greg wants to follow Lara",
  "actor": { "type": "author", "id": "...", "displayName": "Greg Johnson", ... },
  "object": { "type": "author", "id": "...", "displayName": "Lara Croft", ... }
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

**When to use:** To unfollow an author. **User story #6.5:** Unfollow authors. **Requires authentication.**

---

## Followers API

### `GET /api/authors/{AUTHOR_SERIAL}/followers/`

**When to use:** To list authors who follow `AUTHOR_SERIAL`. Paginated.

---

### `GET /api/authors/{AUTHOR_SERIAL}/followers/{FOREIGN_AUTHOR_FQID}`

**When to use:** To check if `FOREIGN_AUTHOR_FQID` is a follower of `AUTHOR_SERIAL`. Returns 200 with author object if yes, 404 if no.

---

### `PUT /api/authors/{AUTHOR_SERIAL}/followers/{FOREIGN_AUTHOR_FQID}`

**When to use:** To accept a pending follow request. **User story #6.3:** Approve or deny follow requests. **Requires authentication as AUTHOR_SERIAL.**

**Why use it:** When someone requests to follow you, you accept via this endpoint.

#### Error Response (404)

```json
{
  "detail": "No pending follow request."
}
```

---

### `DELETE /api/authors/{AUTHOR_SERIAL}/followers/{FOREIGN_AUTHOR_FQID}`

**When to use:** To deny a follow request or remove a follower. **User story #6.3:** Deny follow requests.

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
        "displayName": "Greg Johnson",
        ...
      },
      "object": {
        "type": "author",
        "id": "http://localhost:8000/api/authors/222/",
        "displayName": "Lara Croft",
        ...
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
| #2.9 | Delete entries locally |
| #2.11 | Web browser to manage entries |
| #2.12 | Other authors cannot modify my entries |
| **#3.1** | **Stream shows entries I should know about** |
| **#3.2** | **Stream sorted most recent first** |
| #4.1 | Make entries "public" so everyone can see them |
| #4.2 | Unlisted entries |
| #4.3 | Friends-only entries |
| #4.4 | Friends see friends-only entries in stream |
| **#4.5** | **Followers see unlisted and public entries in stream** |
| **#4.6** | **Everyone sees public entries in stream** |
| **#4.7** | **Everyone can see public/unlisted entries with link** |
| **#4.8** | **Only friends see friends-only entries and images** |
| **#4.9** | **Only node admin sees deleted entries** |
| **#4.10** | **Author's entries visible to them until deleted** |
| #5.1 | Shareable link to public/unlisted entry |
| #5.3 | Public timeline |
| #6.1 | Follow local authors |
| #6.3 | Approve or deny follow requests |
| #6.4 | Know if you have follow requests |
| #6.5 | Unfollow authors |
| #6.6 | Friends (mutual follow) |

---

## Validation: All Closed Part 1 Issues vs Code

This section maps **all 34 closed Part 1 issues** (from GitHub) to the implementation. All work is done on `staging`; after Part 1 verification this will merge to `main`.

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

### Posting (#8, #10, #12–#14, #16, #18, #19)

| Issue | US | User Story | Code Location |
|-------|-----|------------|---------------|
| #8 | 2.1 | Make entries | `author_entries_list` POST; `entry_create`; `UserStory8MakeEntriesTests` |
| #10 | 2.3 | Edit entries locally | `author_entry_detail` PUT; `entry_edit`; `UserStory10EditEntriesTests` |
| #12 | 2.5 | CommonMark entries | `contentType: text/markdown`; `UserStory12And13ContentTypeTests` |
| #13 | 2.6 | Plain text entries | `contentType: text/plain`; `UserStory12And13ContentTypeTests` |
| #14 | 2.7 | Image entries | `entry_image`; base64 content types; `UserStory14ImageEntriesTests` |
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

### Following/Friends (#39, #41–#44)

| Issue | US | User Story | Code Location |
|-------|-----|------------|---------------|
| #39 | 6.1 | Follow local authors | `following_detail` PUT; `follow_toggle`; `UserStory6_1FollowLocalAuthorsTests` |
| #41 | 6.3 | Approve or deny follow requests | `follower_detail` PUT/DELETE; `UserStory6_3FollowApprovalTests` |
| #42 | 6.4 | Know if you have follow requests | `follow_requests_list`; `follow_requests_view`; `UserStory6_4FollowRequestNotificationTests` |
| #43 | 6.5 | Unfollow authors | `following_detail` DELETE; `UserStory6_5UnfollowTests` |
| #44 | 6.6 | Friends (mutual follow) | `are_friends()`; `UserStory6_6FriendsTests` |

**Summary:** All 34 closed Part 1 issues are implemented on `staging` (will merge to `main` after Part 1 verification).

---

## Not Yet Implemented (Part 1)

- **Inbox API** (`POST /api/authors/{id}/inbox/`) – for node-to-node communication (Part 3–5)
- **Comments API** – create, list, like comments
- **Likes API** – like entries/comments
- **Commented API** – list comments by author
- **Liked API** – list likes by author
- **Entry by FQID** – `GET /api/entries/{FQID}/` for remote entry lookup
