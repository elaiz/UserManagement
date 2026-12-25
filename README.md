# UserManagement

## What this is

UserManagement is the admin API plus admin web app for managing users and invites for Elaiz apps. The API still uses DevAuth for local practice. The SPA display name is **UserManagement** and can start Auth0 Universal Login.

## Login

Auth0 is the only production identity provider. We will not build our own password store.

**DevAuth** (`AUTH_MODE=dev`) is for **local learning only**. It accepts documented static HS256 JWTs so you can call protected admin APIs and use Swagger **Authorize** before Auth0 Universal Login is configured. DevAuth is **not** production login and must never be enabled in a real deployment.

When `AUTH_MODE=auth0`, DevAuth tokens are rejected (Auth0 JWT validation lands in a later ticket).

For tenant setup, see [Auth0 application and API registration](docs/auth0-apps.md).
USM login policy is **Both** and **Prompt for Credentials**, with Google as an
identity connection. The SPA starts Auth0 Authorization Code + PKCE login from
**Sign in**, completes `/callback`, and **Sign out** returns to
`http://localhost:5174`. A signed-in Google identity is not administration.
The API still fail-closes Auth0 tokens while `AUTH_MODE=auth0` JWT validation
is unfinished. USM-19 will add DevAuth SPA fallback, API helpers, and `/users`
protection. Before inviting real people, use the
[Auth0 publish checklist](docs/auth0-publish-checklist.md). Hosted-login checks
for Google and personal or organization accounts are in
[USM-30 verification](docs/auth0-usm-30-verification.md).
The [claim, role, and app-id contract](docs/auth0-claims.md) is shared with MUL.
USM-29 documents optional `org_id`, memberships, and `platform:admin`; see also [API changes for USM-29](docs/api-usm-29.md). Existing single-organization in-memory records migrate to one identity plus one membership; rollback is allowed only while every identity still has exactly one membership.
The Auth0 post-login Action source is [docs/auth0-post-login-action.js](docs/auth0-post-login-action.js).
USM-10 copies context-specific claims for personal, organization, and platform
sessions. Manual token checks are in
[USM-10 verification](docs/auth0-usm-10-verification.md).

### DevAuth demo identities

| | Admin | Viewer (for USM-17 403 later) | Platform Super Administrator |
|--|-------|-------------------------------|------------------------------|
| email | `dev-admin@local` | `dev-viewer@local` | `dev-platform@local` |
| `sub` | `dev\|admin` | `dev\|viewer` | `dev\|platform` |
| roles | `["admin"]` | `["viewer"]` | `["admin"]` |
| permissions | `["admin:users","admin:roles","admin:apps","host:apps","media:submit"]` | `[]` | `["platform:admin","admin:users","admin:roles","admin:apps","host:apps","media:submit"]` |
| apps | `["usm","mul"]` | `["usm"]` | `["usm"]` |
| org_id | `org_local` | `org_local` | omitted |
| aud | `https://api.usm.elaiz.local` | same | same |

Full bearer strings: `DEV_ADMIN_TOKEN`, `DEV_VIEWER_TOKEN`, and `DEV_PLATFORM_TOKEN` in [`.env.example`](.env.example) (minted with `DEV_JWT_SECRET`).

When `AUTH_MODE=dev` and the seeded organizations include `org_local`, the API seeds `dev|admin` as an active admin membership of `org_local` and seeds a server-side platform grant for `dev|platform`. Omitting `org_local` skips both fixtures; platform callers must mint a token and provision the grant through `PlatformPrivilegePort`. `AUTH_MODE=auth0` skips seeding entirely. Platform privilege is never inferred from a missing organization. See [docs/auth0-claims.md](docs/auth0-claims.md) and [docs/api-usm-29.md](docs/api-usm-29.md).

Privileged user-route reads and writes, including authenticated 403 denials, emit `privileged_operation` lines on the API process log. Each line includes `actor`, `target`, `scope`, `organization_id`, `action`, and `outcome`. Audit lines omit tokens, emails, and request bodies. Inspect the `user-admin-service` process output. Missing or invalid authentication stays 401 and is not audited.

### Swagger Authorize

```powershell
cd services/user-admin-service
# AUTH_MODE=dev and DEV_JWT_SECRET from .env.example
uv run --env-file ../../.env user-admin-service
```

1. Open http://127.0.0.1:8100/docs
2. Click **Authorize**
3. Paste `DEV_ADMIN_TOKEN` (JWT only; no `Bearer ` prefix)
4. `GET /v1/admin/ping` → `200` with `ok`, `sub`, `roles`
5. Clear Authorize or paste garbage → `401` `{"error":"unauthorized","message":"..."}`
6. Restart with `AUTH_MODE=auth0` → same DevAuth token → `401`
7. Paste `DEV_PLATFORM_TOKEN` and call `GET /v1/platform/users` → `200`

## Scope

This site does not host other desktop apps. It only manages users and access. Desktop apps such as MultiProcessor2 are separate.

## Configuration

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

| Variable | Purpose |
|----------|---------|
| `AUTH_MODE` | `dev` for local DevAuth; `auth0` rejects DevAuth (stub) |
| `API_PORT` | API port (default `8100`) |
| `AUTH0_DOMAIN` | Tenant hostname only, without `https://` or a trailing slash (blank for DevAuth) |
| `AUTH0_AUDIENCE` | USM API identifier: `https://api.usm.elaiz.local` |
| `AUTH0_USM_CLIENT_ID` | USM Admin SPA client ID (blank for DevAuth) |
| `AUTH0_MUL_CLIENT_ID` | MUL Host Native client ID (blank for DevAuth) |
| `DEV_JWT_SECRET` | HS256 secret for DevAuth JWTs (local only) |
| `DEV_ADMIN_TOKEN` | Documented admin bearer JWT |
| `DEV_VIEWER_TOKEN` | Documented viewer bearer JWT |
| `DEV_PLATFORM_TOKEN` | Documented platform Super Administrator bearer JWT |

## Run the API

Requires [uv](https://docs.astral.sh/uv/). Python 3.13 is pinned in `.python-version`; run `uv python install 3.13` if uv cannot find it.

```powershell
cd services/user-admin-service
uv sync
# Loads AUTH_MODE + DEV_JWT_SECRET from repo-root .env (copy .env.example first)
uv run --env-file ../../.env user-admin-service   # listens on 127.0.0.1:8100
curl.exe http://localhost:8100/v1/health   # {"status":"ok"}
uv run pytest
```

On Windows, have Playwright QA run the token-minting code from `services/user-admin-service` with `uv run python`, so it uses the service's Python 3.13 environment and installed `PyJWT` dependency. A global `python` or `py -3` command may resolve the Microsoft Store alias or use an interpreter without the service dependencies; `uv run pytest` does not require either launcher.

## Run the web app

Requires Node.js and npm.

```powershell
cd apps/admin-web
npm install
npm run dev      # http://localhost:5174 (5173 is reserved for MUL)
npm run build
```

The SPA reads public Auth0 settings from the ignored repo-root `.env`:
`AUTH0_DOMAIN`, `AUTH0_USM_CLIENT_ID`, and `AUTH0_AUDIENCE`. Restart Vite after
changing those values. Do not put a client secret in the SPA.


## Repo layout

```
.env.example
.gitignore
docs/
  auth0-post-login-action.js
auth0/
services/
  user-admin-service/      FastAPI admin API (src layout, uv)
    src/user_admin_service/
      api/                 app factory, routers, uvicorn entry
      application/         use cases and ports
      domain/              entities
      adapters/            Auth0, DevAuth, and in-memory adapters
    tests/
apps/
  admin-web/               React 19 + Vite + Tailwind v4 + shadcn/ui
```
