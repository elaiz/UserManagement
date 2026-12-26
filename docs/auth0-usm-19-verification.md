# USM-19 admin website, Auth0 JWT, and logout verification

These checks are manual. They are separate from `uv run pytest` except where
noted. Pytest does not prove Auth0 Universal Login or Google consent.

Google proves identity only. The SPA sends the Auth0 access token to the API,
never a Google identity token. Ordinary signed-in users cannot open `/users`.

Do not record emails, tokens, client secrets, Google secrets, or screenshots
that show secrets.

## Repeatable steps

Copy `.env.example` to `.env`. Keep `AUTH_MODE=dev` for local dashboard QA.
Set `AUTH0_DOMAIN`, `AUTH0_USM_CLIENT_ID`, and `AUTH0_AUDIENCE` before Auth0
SPA checks.

```powershell
cd services/user-admin-service
uv run --env-file ../../.env user-admin-service
```

```powershell
cd apps/admin-web
npm run dev
```

Open `http://localhost:5174/`. A signed-out visit must land on `/login`.

### Local DevAuth dashboard

Local Vite development follows `AUTH_MODE=dev` and shows fixture buttons:

1. **Organization admin** opens `/users` and lists `org_local` users from
   `GET /v1/admin/users`.
2. Invite a viewer and confirm the new row appears.
3. **Viewer** stays signed in and is refused the dashboard.
4. **Platform admin** opens `/users` without selecting a customer organization.
   Since USM-22, the page prompts for an organization and lists nothing until
   one is picked; it then lists users from
   `GET /v1/platform/users?organization_id=` (see
   [USM-22 verification](web-usm-22-verification.md)).
5. **Sign out** clears the DevAuth session and returns to `/login`.
6. Unsigned `/users` returns to `/login`. A bare `/callback` does not create a
   DevAuth session.

`DEV_JWT_SECRET` must not appear in the browser bundle.

### Auth0 SPA

Set `VITE_AUTH_MODE=auth0` and restart Vite when the ignored `.env` still has
`AUTH_MODE=dev`. Production builds default to Auth0 when `VITE_AUTH_MODE` is
unset. Set `VITE_API_BASE_URL` to the hosted API origin before `npm run build`.

1. `/login` shows **Sign in**.
2. **Sign in** starts Authorization Code + PKCE with audience
   `https://api.usm.elaiz.local`, `redirect_uri=http://localhost:5174/callback`,
   and no `client_secret`.
3. Bare `/callback` and `/callback?error=access_denied` stay signed out.
4. After hosted login, the SPA reads namespaced ID token claims. Organization
   admins and platform Super Administrators can open `/users`. Other signed-in
   users see a closed-dashboard message.
5. Organization switch reauthorizes with an `organization` parameter, or with
   no organization for a personal or platform session. Cached user lists are
   discarded.
6. **Sign out** uses Auth0 logout `returnTo=http://localhost:5174`. The
   signed-out root then routes to `/login`. Do not add `/login` to Auth0 logout
   URLs unless that path is also registered.

### API JWT checks

1. `AUTH_MODE=dev`: DevAuth admin ping, session, and user list return 200.
   Viewer list returns 403.
2. `AUTH_MODE=auth0` with blank `AUTH0_DOMAIN`: any bearer token returns 401.
3. `AUTH_MODE=auth0` with a configured domain: a DevAuth HS256 token returns
   401. A valid Auth0 RS256 access token returns 200 on `/v1/admin/ping` and
   `/v1/admin/session`.
4. Admin user routes still require live membership or a platform grant. Until
   USM-12 directory adapters exist, Auth0 organization admins receive 403 on
   user routes unless a matching in-memory membership is present. Optional
   `AUTH0_PLATFORM_SUBJECT` grants one Auth0 `sub` in memory for local platform
   practice.
5. Browser calls from the SPA origin succeed because the API allows CORS for
   `http://localhost:5174`.

`npm run preview` must serve `index.html` for `/login`, `/users`, and
`/callback`.

## Results (2026-12-25, worktree)

Local `.env` used the development tenant hostname. Client IDs and tokens are
not copied here. Ports 5174 and 8100 were already serving the main checkout, so
this run used SPA `5175`/`5176`/`5177` and API `8101`. Registered Auth0
callbacks remain `http://localhost:5174/callback`. Google consent and live
Auth0 access-token ping remain operator steps.

| Check | Result | Notes |
|---|---|---|
| Existing pytest | Pass | `uv run pytest` in `services/user-admin-service`: 59 passed. |
| DevAuth admin ping / session / users | Pass | Admin ping, session, and list returned 200. Viewer list returned 403. Platform list returned 200. |
| Auth0 mode rejects DevAuth HS256 | Pass | With tenant domain configured, DevAuth token ping returned 401 `Invalid Auth0 token`. |
| Blank `AUTH0_DOMAIN` fail-closes | Pass | Auth0 mode ping returned 401. |
| CORS for SPA origin | Pass | Preflight from `http://localhost:5174` returned `Access-Control-Allow-Origin`. |
| `AUTH_MODE=auth0` skips DevAuth platform seed | Pass | `dev\|platform` was not granted. |
| Production SPA build | Pass | `npm run build` succeeded. Bundle did not contain `DEV_JWT_SECRET`. Production mode defaulted to Auth0. |
| SPA lint | Pass | `npm run lint` succeeded. |
| DevAuth `/` to `/login` | Pass | Signed-out root routed to `/login`. Display name **UserManagement**. |
| DevAuth fixture buttons | Pass | Organization admin, Platform admin, and Viewer were shown. |
| DevAuth org admin dashboard | Pass | `/users` listed organization users. Invite added a row. |
| DevAuth viewer gate | Pass | Viewer stayed signed in and the dashboard stayed closed. |
| DevAuth platform dashboard | Pass | Platform admin opened `/users` without a customer organization and listed users. |
| DevAuth sign-out | Pass | Sign out returned to `/login`. |
| Unsigned `/users` and bare `/callback` | Pass | Unsigned `/users` returned to `/login`. Bare DevAuth `/callback` created no session. |
| Auth0 `/login` | Pass | Auth0 mode showed Universal Login **Sign in**, including the Google identity note. |
| Auth0 PKCE authorize | Pass | **Sign in** opened the development tenant authorize endpoint with `response_type=code`, `code_challenge`, `S256`, audience `https://api.usm.elaiz.local`, and no `client_secret` or required `organization`. This run used port 5176 because 5174 was occupied. |
| Auth0 bare and cancelled `/callback` | Pass | Incomplete callback and `access_denied` stayed signed out. |
| Production preview history fallback | Pass | Preview returned 200 for `/login`, `/users`, and `/callback`. |
| Live Auth0 access token ping | Operator | Needs a completed hosted login and a decoded access token discarded after the check. |
| Auth0 org-admin user list | Operator | JWT can authenticate; live membership still 403s until a matching in-memory record or USM-12 adapters exist. |
| Auth0 platform API with `AUTH0_PLATFORM_SUBJECT` | Operator | Set the operator `sub` locally. Missing grant must stay 403. |
| Google consent personas | Operator | Needs Google accounts. Google sign-in still must not grant administration. |
| Logout through root to `/login` after hosted login | Operator | Needs a completed Auth0 session, then **Sign out**. |

Operator follow-up:

1. Run the SPA on registered port 5174 when that port is free.
2. Complete Universal Login, including Google, and confirm admin versus
   non-admin dashboard gates from ID token claims.
3. With `AUTH_MODE=auth0`, confirm a valid access token returns 200 on ping.
4. Confirm **Sign out** returns to root and then `/login`.

Keep results redacted. Do not record emails, tokens, or secrets.
