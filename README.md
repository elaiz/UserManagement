# UserManagement

## What this is

UserManagement is the admin API plus admin web app for managing users and invites for Elaiz apps. The SPA display name is **UserManagement**. Production login is Auth0 Universal Login. Local practice can still use DevAuth.

## Login

Auth0 is the only production identity provider. We will not build our own password store.

**DevAuth** (`AUTH_MODE=dev`) is for **local learning only**. It accepts documented static HS256 JWTs so you can call protected admin APIs and use Swagger **Authorize**. The local SPA can also sign in with documented fixture tokens. DevAuth is **not** production login and must never be enabled in a real deployment.

When `AUTH_MODE=auth0`, the API validates Auth0 RS256 access tokens against the tenant JWKS, issuer, and USM audience. HS256 DevAuth tokens are rejected. A blank `AUTH0_DOMAIN` fail-closes Auth0 mode. Google identity tokens are not API tokens.

For tenant setup, see [Auth0 application and API registration](docs/auth0-apps.md).
USM login policy is **Both** and **Prompt for Credentials**, with Google as an
identity connection. The SPA starts Auth0 Authorization Code + PKCE login from
**Sign in**, completes `/callback`, gates `/users` on organization admin or
`platform:admin` claims, and **Sign out** returns to `http://localhost:5174`,
which then sends a signed-out browser to `/login`. A signed-in Google identity
is not administration. Before inviting real people, use the
[Auth0 publish checklist](docs/auth0-publish-checklist.md). Hosted-login checks
for Google and personal or organization accounts are in
[USM-30 verification](docs/auth0-usm-30-verification.md).
SPA, JWT, admin-gate, and logout checks are in
[USM-19 verification](docs/auth0-usm-19-verification.md).
The [claim, role, and app-id contract](docs/auth0-claims.md) is shared with MUL.
USM-29 documents optional `org_id`, memberships, and `platform:admin`; see also [API changes for USM-29](docs/api-usm-29.md). Existing single-organization in-memory records migrate to one identity plus one membership; rollback is allowed only while every identity still has exactly one membership.
USM-32 adds platform organization lifecycle, administrator delegation, membership suspend/restore, and recovery when an organization has no active administrator. See [API changes for USM-32](docs/api-usm-32.md).
USM-13 adds POST disable and enable for one membership or a whole account. See [API changes for USM-13](docs/api-usm-13.md).
USM-15 adds PUT role replacement for viewer, editor, or admin in one explicit scope; PATCH roles is now a deprecated alias. See [API changes for USM-15](docs/api-usm-15.md).
USM-16 adds PUT app-grant replacement for `usm`/`mul` in one explicit scope; PATCH apps is now a deprecated alias. See [API changes for USM-16](docs/api-usm-16.md).
USM-22 adds the website organization context chip, a scoped member list, and a member detail page with a closed viewer/editor/admin role dropdown. Platform admins pick an organization before any list loads. See [USM-22 verification](docs/web-usm-22-verification.md).
USM-31 adds the Super Administrator global identity directory (`/v1/platform/identities`): paged search with unique identity counts, independent onboarding (including a pinned Google subject), and membership attach and remove by `user_id`. Platform personal-grant changes now work for identities that also have memberships. See [API changes for USM-31](docs/api-usm-31.md).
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

Full bearer strings: `DEV_ADMIN_TOKEN`, `DEV_VIEWER_TOKEN`, and `DEV_PLATFORM_TOKEN` in [`.env.example`](.env.example) (minted with `DEV_JWT_SECRET`). The local SPA may read those fixture tokens. `DEV_JWT_SECRET` is never exposed to the browser.

When `AUTH_MODE=dev` and the seeded organizations include `org_local`, the API seeds `dev|admin` as an active admin membership of `org_local` and seeds a server-side platform grant for `dev|platform`. Omitting `org_local` skips both fixtures; platform callers must mint a token and provision the grant through `PlatformPrivilegePort`. `AUTH_MODE=auth0` skips that DevAuth seeding. Optional `AUTH0_PLATFORM_SUBJECT` grants one Auth0 `sub` in the in-memory platform store for local practice. Platform privilege is never inferred from a missing organization. Auth0 organization-admin user lists still need a matching in-memory membership; live Auth0 directory adapters remain USM-12+. See [docs/auth0-claims.md](docs/auth0-claims.md) and [docs/api-usm-29.md](docs/api-usm-29.md).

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
5. `GET /v1/admin/session` → `200` with `sub`, `email`, `roles`, `permissions`, `apps`, `org_id`

   Ping and session check no permissions, but both return `403` when the caller's membership in the token's `org_id` is suspended or the account is blocked (USM-13).
6. Clear Authorize or paste garbage → `401` `{"error":"unauthorized","message":"..."}`
7. Restart with `AUTH_MODE=auth0` and a configured `AUTH0_DOMAIN` → same DevAuth token → `401`
8. A valid Auth0 access token for audience `https://api.usm.elaiz.local` → ping `200`
9. Paste `DEV_PLATFORM_TOKEN` with `AUTH_MODE=dev` and call `GET /v1/platform/users` → `200`

## Scope

This site does not host other desktop apps. It only manages users and access. Desktop apps such as MultiProcessor2 are separate.

## Configuration

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

| Variable | Purpose |
|----------|---------|
| `AUTH_MODE` | `dev` for local DevAuth; `auth0` validates Auth0 JWTs |
| `API_PORT` | API port (default `8100`) |
| `AUTH0_DOMAIN` | Tenant hostname only, without `https://` or a trailing slash |
| `AUTH0_AUDIENCE` | USM API identifier: `https://api.usm.elaiz.local` |
| `AUTH0_USM_CLIENT_ID` | USM Admin SPA client ID |
| `AUTH0_MUL_CLIENT_ID` | MUL Host Native client ID |
| `AUTH0_PLATFORM_SUBJECT` | Optional local Auth0 `sub` that receives an in-memory platform grant |
| `CORS_ORIGINS` | Comma-separated SPA origins allowed to call the API |
| `VITE_AUTH_MODE` | SPA override. Unset in production. `dev` enables local fixtures |
| `VITE_API_BASE_URL` | Hosted API origin for the SPA. Required for production builds |
| `DEV_JWT_SECRET` | HS256 secret for DevAuth JWTs (local only; never shipped to the SPA) |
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

Local Vite development follows `AUTH_MODE=dev` and shows DevAuth fixture
buttons. Production builds default to Auth0 when `VITE_AUTH_MODE` is unset.
Production builds also require `VITE_API_BASE_URL` so the SPA does not call
each visitor's localhost. `/login`, `/users`, `/users/:id`, `/organizations`,
`/organizations/:id`, `/people`, `/people/:id`, and `/callback` use SPA history
fallback. `npm run test` runs the Vitest unit tests.

The users dashboard calls the API from the browser, so the API enables CORS for
`http://localhost:5174`. Organization admins use `/v1/admin/users`. Platform
admins use `/v1/platform/users` and `/v1/platform/organizations`, and can enter
the dashboard without selecting a customer organization, but must pick one
(`?org=`) before members are listed. Member detail pages at `/users/:id?org=X`
assign roles through the USM-15 `PUT …/roles` routes (USM-22). Switching Auth0
organization context reauthorizes; it does not reuse a cached access token.

USM-34 adds platform-only **Organizations** (`/organizations`: create, rename,
deactivate, allowed apps, appoint and revoke administrators) and **All People**
(`/people`: one row per identity across organizations, independent onboarding,
account disable, personal access, and membership attach, suspend, and remove).
Organization admins see only **Members**; the platform routes redirect them to
`/users` without calling `/v1/platform/*`. Member detail pages also edit app
access and suspend or restore the membership in the active organization only.
Ordinary role edits offer Viewer and Editor; administrators are managed on the
organization page. See
[docs/web-usm-34-verification.md](docs/web-usm-34-verification.md).

### Mixed-account QA (USM-33)

`npm run e2e` in `apps/admin-web` runs the Playwright journeys for platform
admins, two organization admins, a member of two organizations, an independent
person, and a non-admin member. It mints DevAuth persona tokens with
`uv run python`, starts its own API (`DEV_SEED_PROFILE=mixed`) on 8110 and SPA
on 5184, and fails any test that contacts Auth0 or Google. Run
`npm run e2e:install` once to download Chromium. `uv run pytest` covers the
same boundaries at the API. Live Auth0 and Google checks stay manual. See
[docs/qa-usm-33-mixed-accounts.md](docs/qa-usm-33-mixed-accounts.md).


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
