# USM-22 admin website: organization context and role assignment

USM-22 adds an organization context chip, a scoped member list, and a member
detail page at `/users/:id?org=X` with a closed role dropdown. The API is
unchanged; the SPA uses the USM-15 routes:

| Caller | Route | Body |
|--------|-------|------|
| Organization admin | `PUT /v1/admin/users/{user_id}/roles` | `{ "roles": ["editor"] }` (scope is always the token `org_id`) |
| Platform Super Administrator | `PUT /v1/platform/users/{user_id}/roles` | `{ "organization_id": "X", "roles": ["editor"] }` |

User ids may contain `|` (for example `dev|admin`), so route links and API
paths use `encodeURIComponent`.

## Behavior

- **Validated context.** Each page calls `GET /v1/admin/session` once per
  signed-in identity. The session `org_id` must match the signed-in `org_id`
  claim. A mismatch shows a stale-context banner with **Re-authorize**. A 403
  (suspended membership or blocked account) shows a context-denied banner.
  Editing and inviting are disabled until the context is valid.
- **Organization chip.** Organization admins see `Organization: {org_id}` from
  the token. Platform admins pick the active organization from
  `GET /v1/platform/organizations`; the choice is stored in the URL as `?org=`.
- **No all-users default.** With no active organization, the list shows
  "Select an organization" and makes no list call. The USM-19 free-text filter
  and **Show all users** are removed; explicit all-users and independent views
  are USM-34.
- **Detail page.** Shows email, organization, status, and the highest role held
  (admin, then editor, then viewer). `?org` must equal the active organization,
  otherwise the page shows "This membership is outside your active
  organization", stays read-only, and makes no write call.
- **Role policy** (`src/lib/roles.ts`):

  | Caller | Target | Result |
  |--------|--------|--------|
  | No `admin:roles` | any | Read-only, no dropdown or **Save** |
  | Organization admin | not admin | Viewer, Editor |
  | Organization admin | holds `admin` | Read-only with the USM-32 note |
  | Platform admin with `admin:roles` | any | Viewer, Editor, Admin |

  No `platform:admin` or Super Administrator option exists, and there is no
  free-text role input. **Save** stays disabled until the selection changes the
  role list.
- **Save responses.** 200 replaces the row. 401 shows "Your session expired"
  with **Sign in**. 403 shows "You are not allowed to change this role in this
  context", clears the pending edit, and reloads the row and session. 404 shows
  "This membership is no longer in {org}" with **Back to users**. 409 and 422
  show the API message and clear the pending edit.
- **Context changes reset edits.** The role editor is keyed by the context key
  and user id, so any context change drops a pending selection. Changing the
  platform `?org` filter resets the list.

## Automated checks

```powershell
cd apps/admin-web
npm run test    # Vitest: src/lib/roles.test.ts, src/lib/admin-context.test.ts
npm run lint
$env:VITE_API_BASE_URL = "https://api.example.invalid"; npm run build
```

```powershell
cd services/user-admin-service
uv run pytest   # regression only; USM-15 role rules are covered by test_usm15_roles.py
```

## Manual checks (DevAuth)

Use `AUTH_MODE=dev`, the API on 8100, and the SPA on 5174.

1. **Organization admin.** `/users` shows `Organization: org_local`. Invite a
   viewer and open the row. Only Viewer and Editor are offered. Save
   **Editor**. Refresh the detail page and the list; both show `editor`.
2. **Same identity, another membership.** With `DEV_PLATFORM_TOKEN`, create a
   second organization and attach the invited user's id with role `viewer`
   (`POST /v1/platform/identities/{id}/memberships`). Repeat step 1. The
   platform list for the second organization still shows `viewer`.
3. **Admin target.** The organization admin opens `dev|admin`'s detail page.
   The role is read-only with the USM-32 note and there is no **Save**.
4. **Outside the active organization.** The organization admin opens
   `/users/{id}?org=<second org>` directly. The page says the membership is
   outside the active organization, has no **Save**, and sends no PUT.
5. **Platform admin.** `/users` with no `?org` prompts for an organization and
   makes no `/v1/platform/users` call. Pick `org_local`; the URL gains
   `?org=org_local` and the list loads. Open a user: Viewer, Editor, and Admin
   are offered, and the PUT body includes `organization_id`. Switching the
   filter to the second organization replaces the list.
6. **Viewer.** `/users/{id}` redirects to `/` and no save control renders.
7. **Denied context.** Suspend the organization admin's `org_local` membership
   through the platform API and reload: the denied banner appears and editing
   is disabled. Restore it, select a new role, suspend again, then **Save**:
   the result is 403, the error message shows, and the pending edit is
   cleared.
8. **History fallback.** `npm run preview` returns 200 for
   `/users/dev%7Cadmin?org=org_local`.

## Manual checks (Auth0, operator)

Switching organization reauthorizes and lands on `/users`, and the chip shows
the new organization. Until USM-12 adapters land, the organization-admin list
may still return 403 without a matching in-memory membership.

## Results (2026-12-26, worktree)

Ports 5174 and 8100 were serving the main checkout, so this run used SPA 5175,
preview 5176, and API 8101 with `CORS_ORIGINS` set to the 5175 origin. Manual
DevAuth steps were driven with Playwright (Chromium) against those ports.
Emails and tokens are not recorded.

| Check | Result | Notes |
|---|---|---|
| Vitest | Pass | 2 files, 20 tests. |
| SPA lint | Pass | `npm run lint`. |
| Production build | Pass | `npm run build` with a non-localhost `VITE_API_BASE_URL`. Bundle did not contain `DEV_JWT_SECRET`. |
| API pytest | Pass | 155 passed. |
| 1. Organization admin chip, options, save, refresh | Pass | Chip `Organization: org_local`. Options Viewer, Editor. **Save** disabled before an edit. PUT `/v1/admin/users/{id}/roles` body `{"roles":["editor"]}`. Detail and list showed Editor after reload. |
| 2. Other membership unchanged | Pass | After org-admin saves in `org_local`, the second organization still listed `viewer`. |
| 3. Admin target read-only | Pass | USM-32 note shown, no **Save**. |
| 4. Outside the active organization | Pass | Other-org and missing `?org` both showed the outside message. No **Save**, no PUT sent. |
| 5. Platform admin | Pass | No `/v1/platform/users` call before selection. `?org=org_local` loaded the list. Options Viewer, Editor, Admin. PUT body `{"organization_id":"org_local","roles":["viewer"]}`. Filter switch showed only the second-organization row. |
| 6. Viewer | Pass | Detail deep link redirected to `/`. |
| 7. Denied context and 403 on save | Pass | Suspended membership showed the denied banner and disabled invite. A save after suspension returned 403, showed the not-allowed message, cleared the editor, and left the role unchanged. Membership restored afterwards. |
| 8. Preview history fallback | Pass | `/users/dev%7Cadmin?org=org_local` returned 200 with the SPA shell. |
| Stale-context banner | Unit | DevAuth tokens cannot produce a session/claims mismatch; covered by `admin-context.test.ts`. |
| Auth0 organization switch | Operator | Needs a hosted Auth0 login. |

Keep results redacted. Do not record emails, tokens, or secrets.
