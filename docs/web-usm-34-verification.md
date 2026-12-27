# USM-34 admin website: organizations, delegated admins and independent users

USM-34 adds platform-only Organizations and All People areas to the admin SPA
and extends the scoped member pages with app access and membership
suspension. The API is unchanged; every call goes to `VITE_API_BASE_URL` and
the SPA never calls the Auth0 Management API.

## Routes

| Route | Who | Purpose |
|-------|-----|---------|
| `/users`, `/users/:id?org=X` | Organization admin, platform admin | Members of the active organization: invite, role, apps, suspend or restore in this organization |
| `/organizations` | Platform admin | List and create organizations |
| `/organizations/:id` | Platform admin | Rename, deactivate or reactivate, allowed apps, appoint and revoke administrators |
| `/people?scope=&org=&q=&page=` | Platform admin | All People directory, independent onboarding |
| `/people/:id` | Platform admin | Account, personal access, and one card per membership |

Platform routes are wrapped in `PlatformGate`. Children mount, and so make
platform API calls, only when the validated context is `platform`. An
organization admin is redirected to `/users`; a signed-in user without admin
claims is redirected to `/`; a stale, denied, or no-organization context
shows the context banner only.

## API calls used

| Area | Route |
|------|-------|
| Directory (USM-31) | `GET /v1/platform/identities?scope=all\|independent\|organization&organization_id&q&offset&limit`, `GET /v1/platform/identities/{id}`, `POST /v1/platform/identities`, `POST /v1/platform/identities/{id}/memberships`, `DELETE /v1/platform/identities/{id}/memberships/{org}` |
| Organizations (USM-32) | `GET\|POST /v1/platform/organizations`, `GET\|PATCH /v1/platform/organizations/{id}`, `POST …/{id}/deactivate`, `POST …/{id}/reactivate`, `PATCH …/{id}/allowed-apps`, `GET\|POST …/{id}/administrators`, `DELETE …/{id}/administrators/{user_id}` |
| Suspend versus disable (USM-13) | `POST /v1/admin/users/{id}/disable\|enable` with `{"scope":"membership","organization_id":X}`; `POST /v1/platform/users/{id}/disable\|enable` with `scope` `membership` or `account` |
| Apps (USM-16) | `PUT /v1/admin/users/{id}/apps`; `PUT /v1/platform/users/{id}/apps` with `organization_id` string or `null` (personal) |
| Roles (USM-15) | `PUT /v1/admin/users/{id}/roles`; `PUT /v1/platform/users/{id}/roles` with `organization_id` string or `null` (personal) |

Ids may contain `|`, so route links and API paths use `encodeURIComponent`.

## Behavior

- **Navigation.** `navItems` (`src/lib/admin-views.ts`) returns Members for
  every context and adds Organizations and All People only for `platform`.
  Links carry `aria-current="page"` when active.
- **Scope labels.** Every card shows a text badge: Personal, Organization, or
  Platform. Error messages name the affected scope, for example
  "You are not allowed to make this change in Organization: Org B."
- **All People.** Filters live in the URL (`src/lib/directory-query.ts`). An
  unknown scope falls back to All. Organization scope without an organization
  asks the admin to pick one and sends no request. Changing scope,
  organization, or search returns to page 0. Pages hold 25 people and show
  "Showing X–Y of N". Results are keyed by context and query, so a filter or
  context change clears the old rows before the new ones arrive. Each identity
  is one row, with its memberships listed or "Independent".
- **Independent onboarding** uses `POST /v1/platform/identities` with email,
  optional Auth0 subject, a personal Viewer or Editor role, and personal apps.
  A 409 says the email or subject already exists; identities are never linked
  by email. `/users` no longer offers the free-text independent invite; it
  always invites into the active organization.
- **Person detail.** The account card disables or enables the whole account.
  The disable dialog lists every membership and personal access; enabling
  notes that suspended memberships stay suspended. The personal card edits
  personal role and apps (`organization_id: null`). Each membership card shows
  status, roles, effective apps, and an inactive-organization label, and can
  edit role and apps (within the organization's allowed apps), suspend or
  restore in that organization only, or remove the membership. **Add
  membership** offers organizations the person is not in, Viewer or Editor,
  and apps within that organization's allowed apps; it starts as invited.
- **Organizations.** Create takes a name and allowed apps (default
  UserManagement); 409 shows "Name already used". Rename saves directly.
  Deactivate confirms with the member count from a `limit=1` directory
  search. Removing an allowed app confirms that stored grants stay but stop
  working; adding one saves directly.
- **Administrators.** Appoint searches and pages current members who are not
  administrators; people outside the organization must first get a membership
  from All People. Revoke confirms and warns when no active administrator
  would remain. The membership and any viewer or editor role are kept.
- **Role policy** (`src/lib/roles.ts`). Ordinary role edits offer Viewer and
  Editor only, for organization and platform admins alike. An admin target is
  read-only with "Administrators are appointed and revoked by platform
  administrators on the organization page." This replaces the USM-22 platform
  Admin option.
- **Member detail.** Adds an app editor for the membership (platform admins see
  the organization ceiling, and no extra apps until that ceiling is loaded) and
  **Suspend in this organization** / **Restore**.
  There is no account-wide control here. Platform admins get links to the
  person in All People and, for admin targets, to the organization page.
- **Writes and refresh.** After every write the page re-fetches from the API.
  401 shows "Your session expired" with **Sign in**; 403 shows the not-allowed
  message, refreshes the session context, and reloads the data; 404 says the
  record no longer exists; 409 and 422 show the API message.
- **Accessibility.** Loading uses `role="status"` with `aria-live="polite"`;
  errors use `role="alert"` with **Retry**. Tables have screen-reader
  captions. Confirmations use the Radix alert dialog: Escape cancels and focus
  returns to the trigger.

## Automated checks

```powershell
cd apps/admin-web
npm run test    # Vitest: admin-views, appoint, directory-query, impact, roles, admin-context
npm run lint
$env:VITE_API_BASE_URL = "https://api.example.invalid"; npm run build
```

```powershell
cd services/user-admin-service
uv run pytest   # regression only; no API changes
```

```powershell
rg -n "auth0.*management|ManagementClient|/api/v2" apps/admin-web/src   # no matches
```

## Manual checks (DevAuth)

Use `AUTH_MODE=dev`, the API on 8100, and the SPA on 5174. In-memory state
resets when the API restarts, so "reload" below means a browser reload.

1. **Viewer.** `/`, `/users`, `/people`, `/organizations` all land on the
   "no admin access" home page with no `/v1/platform/*` request.
2. **Organization admin direct navigation.** Nav shows Members only.
   `/people`, `/people/dev%7Cadmin`, `/organizations`, and
   `/organizations/org_local` redirect to `/users` with no `/v1/platform/*`
   request.
3. **Organization admin member management.** Invite a viewer, open it, add
   MultiProcessor, save, reload: persisted. Suspend in this organization (the
   dialog names `org_local` only), reload: disabled; Restore. No account
   control. `dev|admin` shows a read-only role, and removing UserManagement
   returns the 403 message.
4. **Organizations.** Create "Org B"; a duplicate shows "Name already used".
   Rename and reload. Remove MultiProcessor from `org_local`: the dialog
   explains the impact; Cancel leaves it unchanged. Deactivate Org B (dialog
   shows the member count), see Inactive in the list, reactivate.
5. **Administrators.** Attach the invited user to Org B from All People,
   appoint from Org B, reload: listed. Revoke: the dialog warns that no active
   administrator remains; the membership stays with its viewer role.
6. **All People.** The shared identity appears once with both memberships.
   Independent hides it; Organization = Org B lists only Org B members;
   partial email search works; with more than 25 people, paging and the
   summary are correct.
7. **Independent user.** Onboard with personal UserManagement: detail shows
   Independent. Change personal apps and role, reload: persisted. Add an Org B
   membership, then remove it (dialog says the person becomes independent):
   independent again with personal access unchanged.
8. **Suspend versus disable.** Suspend in Org B only; `org_local` stays
   active. Disable account: the dialog lists every membership and personal
   access; membership statuses stay raw. Enable account: Org B stays
   suspended.
9. **Scope switch.** Platform `/users?org=org_local`, then select Org B: the
   list clears and reloads.
10. **Denied API.** Suspend the organization admin's membership through the
    platform API while their member detail is open, then save: 403 message,
    edit cleared, denied banner shown. Restore afterwards.
11. **Accessibility.** Keyboard through nav, forms, and dialogs; Escape
    cancels and focus returns. Loading and errors are announced.
12. **No Management API.** The `rg` check returns nothing; every request goes
    to `VITE_API_BASE_URL`.
13. **History fallback.** `npm run preview` returns 200 for
    `/people/dev%7Cadmin` and `/organizations/org_local`.

## Manual checks (Auth0, operator)

Switching organization reauthorizes, lands on `/users`, and drops prior
results. Platform views need an Auth0 Super Administrator subject
(`AUTH0_PLATFORM_SUBJECT` for local practice).

## Results (2026-12-26, worktree)

Ports 5174 and 8100 were serving the main checkout, so this run used SPA 5175,
preview 5176, and API 8101 with `CORS_ORIGINS` set to the 5175 origin. Manual
DevAuth steps were driven with Playwright (Chromium) against those ports.
Emails and tokens are not recorded.

| Check | Result | Notes |
|---|---|---|
| Vitest | Pass | 5 files, 64 tests. |
| SPA lint | Pass | `npm run lint`. |
| Production build | Pass | `npm run build` with a non-localhost `VITE_API_BASE_URL`. |
| API pytest | Pass | 155 passed. |
| 1. Viewer | Pass | Four paths landed on the home page; no `/v1/platform` call. |
| 2. Organization admin direct navigation | Pass | Nav showed Members only; four platform paths redirected to `/users`; no `/v1/platform` call. |
| 3. Organization admin member management | Pass | `PUT /v1/admin/users/{id}/apps` persisted after reload. Suspend dialog named `org_local` only; Escape returned focus to the trigger. Restore worked. No account control. Admin target read-only; removing UserManagement returned 403. |
| 4. Organizations | Pass | Create, 409 "Name already used", rename after reload, allowed-apps removal dialog cancelled with no change, deactivate dialog showed "0 members are affected.", Inactive in list, reactivated. |
| 5. Administrators | Pass | Appointed and listed after reload. Revoke warned no active administrator; membership kept with `["viewer"]`. |
| 6. All People | Pass | Shared identity in one row with both memberships. Independent and Org B filters correct. Partial search returned one row. 26 seeded identities paged as "Showing 1–25 of 26" then "Showing 26–26 of 26" with `page=1` in the URL. |
| 7. Independent user | Pass | `POST /v1/platform/identities`. Personal apps and role persisted after reload. Membership added then removed with the independent warning; personal apps unchanged. |
| 8. Suspend versus disable | Pass | Org B suspended alone. Account disable dialog listed both memberships and personal access. After enable, account active and Org B still disabled. |
| 9. Scope switch | Pass | Selecting Org B removed `org_local` rows and listed Org B members. |
| 10. Denied API | Pass | Save returned 403 with the not-allowed message and the denied banner appeared. Membership restored. |
| 11. Accessibility | Partial | Escape and focus return checked in step 3; roles and captions are in the markup. Screen-reader pass not run. |
| 12. No Management API | Pass | `rg` returned nothing; 272 browser API requests all went to the API origin. |
| 13. Preview history fallback | Pass | `/people/dev%7Cadmin`, `/organizations/org_local`, and `/people?scope=independent` returned 200 with the SPA shell. |
| Auth0 organization switch | Operator | Needs a hosted Auth0 login. |

Keep results redacted. Do not record emails, tokens, or secrets.
