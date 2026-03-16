[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/bRZK9dqv)
CMPUT404-project-socialdistribution
===================================

CMPUT404-project-socialdistribution

See [the web page](https://uofa-cmput404.github.io/general/project.html) for a description of the project.

Make a distributed social network!

## Part 2 Status

**All Part 2 user stories implemented:**

- **Comments/Likes (US 7.1–7.5):** Comment on entries, like entries, like comments, see entry likes, friends-only comment visibility
- **Following/Friends (US 6.7–6.8):** Unfriend by unfollowing, node tracks followers/following/friends with API and UI
- **Node Management (US 8.1–8.5):** Node-hosted images in CommonMark, admin add/modify/delete authors, signup with admin approval, RESTful inbox interface, well-indexed database
- **API fixes:** `GET /followers/`, `GET /following/`, `GET /friends/` now return correct `type` and key names per spec

See [docs/API.md](docs/API.md) for the full Part 2 API reference.

## Part 1 Status

**All 34 closed Part 1 issues** have been verified as implemented :

- **Identity (#1–#7):** Consistent identity, multiple authors, public profile, GitHub import, profile entries, edit profile, web manage profile
- **Posting (#8, #10, #12–#14, #16, #18, #19):** Make/edit/delete entries, plain text, CommonMark, images, web browser management, other authors cannot modify
- **Reading (#20, #25):** Stream, stream sorted most recent first
- **Visibility (#26–#35):** Public, unlisted, friends-only, deleted; correct visibility rules for stream, link access, admin
- **Sharing (#36, #38):** Shareable link, public timeline
- **Following/Friends (#39, #41–#44):** Follow, approve/deny, follow requests, unfollow, friends

See [docs/API.md](docs/API.md) → **Validation: All Closed Part 1 Issues vs Code** for the full mapping of each GitHub issue to code.

## API Documentation

- **[API Documentation (Part 2)](docs/API.md)** – REST API reference with when/how/why, request/response examples, and JSON field descriptions for all implemented endpoints.

### Service Information (for HTTP clients)

| Property | Value |
|----------|-------|
| **Service address** | `http://localhost:8000` (local) or your deployment URL (e.g. `https://your-app.herokuapp.com` when deployed) |
| **API prefix** | `/api/` |
| **Authentication** | Session-based (cookies). Log in via `POST /login/` or the web UI at `/login/`. Log out via `POST /logout/` (web UI provides a form). For programmatic access, use Django session cookies. |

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
