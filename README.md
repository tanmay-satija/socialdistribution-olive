[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/bRZK9dqv)
CMPUT404-project-socialdistribution
===================================

CMPUT404-project-socialdistribution

See [the web page](https://uofa-cmput404.github.io/general/project.html) for a description of the project.

Make a distributed social network!

## Part 4 Status (Federation)

**Federated with 3 external teams:**

| Team | Node URL | Status |
|------|----------|--------|
| Goldenrod | `https://project-goldenrod-14cd0545de04.herokuapp.com/api/` | Active — syncing entries |
| Slategrey | `https://socialdis-e38af8bf27a5.herokuapp.com/api/` | Active — inbox connected |
| Turquoise | `https://socialdistribution-swayam-efe67e3b995d.herokuapp.com/api/` | Active — inbox connected |

**Implemented for Part 4:**
- **Node-to-Node Auth (US 8.8, 8.9):** All inbound requests from remote nodes authenticated via HTTP Basic Auth. Each connected node has separate inbound and outbound credentials managed through the admin panel.
- **Remote Following (US 6.2):** Local authors can follow remote authors across all 3 federated nodes. Follow requests are delivered to remote inboxes. Remote authors are browsable via the Remote Authors page.
- **Entry Federation (US 2.2, 2.3, 2.5):** Public and unlisted entries are pushed to remote followers' inboxes on creation, edit, and deletion. Friends-only entries are sent to mutual followers only.
- **Likes & Comments Federation (US 7.x):** Likes and comments on remote entries are forwarded to the entry author's inbox. Likes and comments received on local entries are re-broadcast to all remote followers.
- **Image Distribution (US 5.2):** Base64-encoded image entries are distributed to remote followers alongside text entries.
- **Node Management (US 8.4, 8.6, 8.7, 8.10):** Nodes can be added, edited, tested, deactivated, and removed via the admin panel at `/admin-panel/nodes/`. Deactivating a node immediately blocks all inbound and outbound communication.

## Part 3 Status (Distributed / Connected Nodes)

**All Part 3 user stories implemented:**

- **Entry Distribution (US 2.2, 2.4, 2.10):** Entries created, edited, or deleted are automatically sent to remote followers' inboxes. Public/unlisted go to all followers; friends-only go to mutual followers only.
- **Image Distribution (US 5.2):** Image entries (base64) are distributed to remote followers alongside text entries.
- **Remote Following (US 6.2):** Follow remote authors, browse remote author directories, see their entries in your stream. Follow requests are delivered to remote inboxes.
- **Node Connections (US 8.4, 8.6, 8.7):** Admin panel to add, edit, test, deactivate, and remove remote node connections. Deleting a node also cleans up all remote author stubs associated with that node.
- **Node Authentication (US 8.8, 8.9, 8.10):** Inbound requests from remote nodes require valid HTTP Basic Auth credentials. Outbound requests use HTTP Basic Auth (no tokens). Inactive nodes are automatically blocked. Admins can disable node-to-node interfaces for bad connections.
- **FQID Resolution (US 8.16):** Remote objects (authors, entries, comments, likes) are identified and resolved by their fully-qualified IDs for interoperability.

## Part 2 Status

**All Part 2 user stories implemented:**

- **Comments/Likes (US 7.1–7.5):** Comment on entries, like entries, like comments, see entry likes, friends-only comment visibility
- **Following/Friends (US 6.7–6.8):** Unfriend by unfollowing, node tracks followers/following/friends with API and UI
- **Node Management (US 8.1–8.5):** Node-hosted images in CommonMark, admin add/modify/delete authors, signup with admin approval, RESTful inbox interface, well-indexed database
- **API fixes:** `GET /followers/`, `GET /following/`, `GET /friends/` now return correct `type` and key names per spec

## Part 1 Status

**All 34 closed Part 1 issues** have been verified as implemented:

- **Identity (#1–#7):** Consistent identity, multiple authors, public profile, GitHub import, profile entries, edit profile, web manage profile
- **Posting (#8, #10, #12–#14, #16, #18, #19):** Make/edit/delete entries, plain text, CommonMark, images, web browser management, other authors cannot modify
- **Reading (#20, #25):** Stream, stream sorted most recent first
- **Visibility (#26–#35):** Public, unlisted, friends-only, deleted; correct visibility rules for stream, link access, admin
- **Sharing (#36, #38):** Shareable link, public timeline
- **Following/Friends (#39, #41–#44):** Follow, approve/deny, follow requests, unfollow, friends

## API Documentation

- **[Full API Documentation](docs/API.md)** — REST API reference covering Parts 1–4 with when/how/why, request/response examples, authentication details, and JSON field descriptions for all endpoints.

### Service Information (for HTTP clients)

| Property | Value |
|----------|-------|
| **Service address** | `http://localhost:8000` (local) / `https://socialdist-3a179dac7e61.herokuapp.com` (production) |
| **API prefix** | `/api/` |
| **Authentication (local users)** | Session-based (cookies). Log in via `POST /login/` or the web UI at `/login/`. Log out via `POST /logout/`. For programmatic access, HTTP Basic Auth against Django user accounts also works (e.g. `curl -u username:password`). |
| **Authentication (remote nodes)** | HTTP Basic Auth with credentials registered in the Node admin panel. See [Node-to-Node Authentication](docs/API.md#node-to-node-authentication). |

### Quick Start (Local Development)

```bash
# Clone and set up
git clone <repo-url>
cd w26-socialdistribution-project-olive-1

# Create virtual environment (Mac/Linux)
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run migrations
python3 manage.py migrate

# Create a superuser (admin)
python3 manage.py createsuperuser

# Run the test suite
python3 manage.py test api.tests

# Run the development server
python3 manage.py runserver
```

Then visit `http://localhost:8000/` for the web UI, or `http://localhost:8000/api/` for the browsable API.

### Deployment (Heroku)

The project includes a `Procfile` for Heroku deployment:

```
web: gunicorn socialdistribution.wsgi --log-file -
```

Set `DATABASE_URL` to a PostgreSQL URL and `DJANGO_SECRET_KEY` to a secure random value. Static files are served via WhiteNoise.

### Tech Stack

| Component | Technology |
|-----------|------------|
| **Backend** | Django 5.2, Django REST Framework 3.16 |
| **Database** | PostgreSQL (production), SQLite (development) |
| **Static files** | WhiteNoise |
| **HTTP client** | `requests` (for node-to-node communication) |
| **Deployment** | Heroku with Gunicorn |

## License

- The MIT License

## Copyright

The authors of the repository:-

- Divit Singhal
- Prisha Sarna
- Rohan Jethwani
- Syed Ayman Quadri
- Tanmay Satija
- Vansh Taneja
