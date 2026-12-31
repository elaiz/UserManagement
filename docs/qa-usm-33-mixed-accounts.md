# USM-33 mixed-account QA: Google login, independent accounts, delegated admins

USM-33 adds a regression suite for mixed accounts: platform Super
Administrators, organization admins, a person who belongs to two
organizations, an independent person, and a non-admin member. One persona
catalog drives three consumers:

- service tests (`services/user-admin-service/tests/test_usm33_mixed_accounts.py`);
- the local API seed (`DEV_SEED_PROFILE=mixed`);
- minted DevAuth tokens for Playwright (`apps/admin-web/e2e/`) and Flo'testa.

Offline automation is DevAuth only and needs no Auth0 tenant or Google
account. Live Auth0 and Google checks stay manual (cases M1–M10 below).

## Personas

The catalog lives in
`services/user-admin-service/src/user_admin_service/adapters/devauth/fixtures.py`.
Emails are synthetic `@local` addresses. Tokens are never written to the repo.

Organizations seeded next to the existing `org_local` ("Local Dev Org"):

| Organization | Name | Allowed apps |
|---|---|---|
| `org_a` | Org A | UserManagement, MultiProcessor |
| `org_b` | Org B | UserManagement |

| Persona key | `sub` | Memberships and grants | Token context |
|---|---|---|---|
| `platform` | `dev\|platform` | Platform grant, no membership | No `org_id`; `platform:admin` |
| `org_a_admin` | `dev\|org-a-admin` | `org_a` admin (usm, mul) | `org_id=org_a`; admin |
| `org_b_admin` | `dev\|org-b-admin` | `org_b` admin (usm) | `org_id=org_b`; admin |
| `shared_org_a` | `dev\|shared` | `org_a` editor (usm, mul) | `org_id=org_a`; not admin |
| `shared_org_b` | `dev\|shared` | `org_b` viewer (usm) | `org_id=org_b`; not admin |
| `independent` | `dev\|independent` | No membership; personal viewer, usm, active | No `org_id`; not admin |
| `nonadmin` | `dev\|nonadmin` | `org_a` viewer (usm) | `org_id=org_a`; not admin |

`shared_org_a` and `shared_org_b` are the same identity signed in to two
organization contexts. Each token copies the claims of one membership only.

`DEV_SEED_PROFILE` is read only when `AUTH_MODE=dev`:

- blank: today's seed (`org_local`, `dev|admin`, `dev|platform`);
- `mixed`: adds Org A, Org B, and the personas above;
- any other value: the API refuses to start, which catches typos.

Under `AUTH_MODE=auth0` the setting is ignored and nothing is seeded.

## Run it

Use `uv run python` from `services/user-admin-service` for the minting
command. A global `python` or `py -3` may be the Microsoft Store alias or lack
`PyJWT`.

| Command (Windows) | Where | Expected |
|---|---|---|
| `uv sync; uv run pytest` | `services/user-admin-service` | All pass, including `test_usm33_mixed_accounts.py` |
| `uv run python -m user_admin_service.adapters.devauth.fixtures --out ..\..\apps\admin-web\e2e\.auth\personas.json` | `services/user-admin-service` | "Wrote 7 DevAuth personas"; the file is git-ignored |
| `npm.cmd install; npm.cmd run test; npm.cmd run lint` | `apps/admin-web` | Vitest unchanged; lint clean, including `e2e/` |
| `npm.cmd run e2e:install; npm.cmd run e2e` | `apps/admin-web` | All journeys pass; the theme journey is skipped with "USM-20 theme toggle not shipped" |
| `npm.cmd run e2e:report` | `apps/admin-web` | Opens the last HTML report |
| `git status --ignored apps/admin-web/e2e/.auth` | repo root | Persona file is ignored, never staged |

`npm run e2e` does everything else itself:

- Global setup mints `e2e/.auth/personas.json` with `uv run python`.
- It starts its own API on `127.0.0.1:8110` (`AUTH_MODE=dev`,
  `DEV_SEED_PROFILE=mixed`) and SPA on `localhost:5184` (`VITE_AUTH_MODE=dev`).
  A running 5174/8100 dev stack is not touched. Override the ports with
  `USM_E2E_API_PORT` and `USM_E2E_SPA_PORT`.
- DevAuth values come from the committed `.env.example`; a local `.env` is not
  needed, and its Auth0 settings are blanked for the run.
- The tests run serially in Chromium because the API state is in memory.
  Specs that change seeded personas restore them afterwards.
- Every test aborts and counts requests to `*.auth0.com`,
  `accounts.google.com`, and `*.googleapis.com`, and fails if any were made.
- Sign-in writes a minted token to `sessionStorage["usm.dev.session"]`, which
  is how the SPA stores a DevAuth session. No SPA code changed.

Run the local API with the mixed seed for manual or Flo'testa checks:

```powershell
cd services/user-admin-service
$env:AUTH_MODE = "dev"; $env:DEV_SEED_PROFILE = "mixed"
uv run user-admin-service   # 127.0.0.1:8100
```

### CI commands (for USM-26)

No workflow is added here; USM-26 owns CI. The suite needs no secrets and no
network access beyond package installs:

```text
cd services/user-admin-service && uv sync && uv run pytest
cd apps/admin-web && npm ci && npx playwright install --with-deps chromium && npm run e2e
```

## Coverage map

| Ticket area | Service tests | Playwright |
|---|---|---|
| USM-25 baseline: invite, role change, theme | — | `baseline-usm25.e2e.ts` (theme skips until USM-20) |
| Organization lifecycle (USM-32/34) | `test_organization_lifecycle_gates_admin_routes` | `organizations.e2e.ts` |
| Delegated administrators (USM-32/34) | `test_delegation_appoint_and_revoke_shared_member_in_org_b` | `delegation.e2e.ts` |
| Independent onboarding with a pinned Google subject (USM-31) | `test_independent_onboarding_with_pinned_google_subject` | `independent.e2e.ts` |
| Roles and apps per membership (USM-15/16) | `test_org_a_role_and_app_changes_leave_org_b_unchanged`, `test_mul_grant_outside_org_b_ceiling_stays_ineffective` | `membership-roles-apps.e2e.ts` |
| Organization admin isolation and no platform reach | `test_org_admins_list_only_their_own_members`, `test_org_a_admin_cannot_touch_org_b_only_member`, `test_org_admin_is_denied_every_platform_route` | `scope-boundaries.e2e.ts` |
| Non-admin denial | `test_non_admin_personas_get_no_member_data` | `scope-boundaries.e2e.ts` |
| Scope switching | `test_scope_switch_returns_one_projection_per_organization`, `test_persona_sessions_carry_one_context` | `scope-boundaries.e2e.ts` |
| Membership suspension versus account disable (USM-13) | `test_membership_suspension_versus_account_disable`, `test_disabling_an_org_admin_account_blocks_admin_routes` | `suspension.e2e.ts` |
| Seed profile and minting | `test_mixed_profile_seeds_*`, `test_mixed_seed_is_idempotent`, `test_profile_is_ignored_under_auth0`, `test_unknown_profile_fails_at_startup`, `test_persona_tokens_are_deterministic_and_written_by_cli` | Global setup |
| Live Auth0 and Google | — | Manual cases M1–M10 |

Current behavior pinned by these tests:

- An organization admin who targets a member of another organization gets
  **404**, because the membership does not exist in the caller's organization.
  Naming another organization in a disable body gets **403**.
- No API grants platform privilege. An organization admin calling any
  `/v1/platform/*` route gets 403, and server state, including the platform
  grant list, is unchanged.
- The member detail page does not load the organization ceiling for
  organization admins, so Org B's admin can tick MultiProcessor. Saving
  returns the 403 "not allowed" message and nothing is stored. The platform
  view of the same member shows MultiProcessor as "(not allowed)".

## Flo'testa

Flo'testa builds cases from the Jira ticket and the approved plan, not from
this file, so the catalog below mirrors the plan. Flo'testa has no Blocked
state: a blocked case stays Pending with a note that starts `BLOCKED:` and the
reason. It is never marked Passed or deleted.

When regenerating the USM-33 session, delete or revise generated cases that
assert superseded org-first USM behavior: Prompt for Organization or Business
Users on the USM client, `organization_usage: require` or `pre_login_prompt`
for USM, or an organization being required before credentials. Keep MUL cases
that assert Native, Individuals / `deny`, and `multiprocessor://callback`. Do
not edit the completed USM-9, USM-19, or USM-30 sessions.

Automated Web cases use site key `UI` = `http://localhost:5174` and `api` =
`http://127.0.0.1:8100`. Start the API with `DEV_SEED_PROFILE=mixed`, run the
minting command first, and have each script read
`${TARGET_REPO_PATH}/apps/admin-web/e2e/.auth/personas.json` and set
`sessionStorage["usm.dev.session"]`. Restart the API without the profile
afterwards.

### Automatable cases (DevAuth)

- **A1 Baseline invite.** The organization admin fixture invites a viewer in
  `org_local`; the row persists after reload.
- **A2 Baseline role change.** Viewer to Editor on member detail persists after reload.
- **A3 Organization admin isolation.** `org_a_admin` lists only Org A members;
  `org_b_admin` lists only Org B members.
- **A4 No platform reach.** For `org_a_admin`, `/people` and `/organizations`
  redirect to `/users`; `GET /v1/platform/users` with that token returns 403.
- **A5 Non-admin denial.** `nonadmin` and `independent` see the closed-dashboard
  message on `/users`, `/people`, and `/organizations`; `/v1/admin/users` returns 403.
- **A6 Organization lifecycle.** Platform creates, deactivates, and reactivates
  an organization; each step persists after reload.
- **A7 Delegation.** Appoint, then revoke `dev|shared` as Org B administrator;
  persists after reload; the membership is kept as viewer.
- **A8 Independent onboarding.** Pinned Google-style subject; a duplicate gives
  409; attach and remove an Org B membership.
- **A9 Per-membership grants.** Role and app changes for `dev|shared` in Org A
  do not change Org B.
- **A10 Scope switch.** Platform `/users?org=org_a`, then Org B, shows no Org A rows.
- **A11 Suspension.** Suspending in Org A leaves Org B active; account disable
  then enable keeps Org A suspended.

### Manual cases (live Auth0, operator)

Run with `AUTH_MODE=auth0`, `VITE_AUTH_MODE=auth0`, and the SPA on the
registered port 5174. An operator performs every Google step.

- **M1 Client registration.** Auth0 client **Cubicle Ninja User Management** is
  a Single Page Application with callbacks `http://localhost:5174/callback` and
  `http://localhost:5174`, logout URL and web origin `http://localhost:5174`,
  no 5173 entry, and no wildcard. The SPA title and heading read **UserManagement**.
- **M2 Login policy.** Login Experience is **Both** with **Prompt for
  Credentials** after save and reopen; Google (`google-oauth2`) is enabled for
  the client.
- **M3 Google first.** Universal Login asks for credentials first with no
  organization prompt. A personal Google account with no memberships completes
  without an organization.
- **M4 Organization selection.** A Google person with memberships is offered
  only their permitted organizations after credentials. An organization admin
  lands on `/users` listing only that organization's members.
- **M5 Personal versus organization.** **Switch organization** and **Personal
  or platform** reauthorize; `org_id` is present or absent in the decoded token
  as expected; earlier rows are cleared.
- **M6 Cancellation.** Cancelling at Google or Universal Login returns
  `/callback?error=access_denied`; the SPA stays signed out on `/login`.
- **M7 Logout.** **Sign out** returns through `http://localhost:5174` to
  `/login`. Back or reload does not restore the session; the next sign-in asks
  for credentials.
- **M8 Non-admin denial.** A Google identity with no grants sees the
  closed-dashboard message and no admin data; API calls return 403.
- **M9 Platform via Auth0.** Only when `AUTH0_PLATFORM_SUBJECT` is set: the
  personal session reaches Organizations and All People and an organization
  session of the same person does not. Otherwise `BLOCKED:`.
- **M10 MUL unchanged.** Cubicle Ninja MultiProcessor stays Native,
  Individuals / `organization_usage: deny`, callback `multiprocessor://callback`.

Never record tokens, client IDs, organization or connection ids, emails, or
screenshots that show them. Decode tokens in the browser only and discard them.

## Evidence

Results are sanitized: no tokens, client IDs, organization ids from Auth0,
emails of real people, or screenshots.

### Automated (2026-12-26, worktree, Windows)

| Check | Result | Notes |
|---|---|---|
| Service pytest | Pass | 198 passed, 43 of them in `test_usm33_mixed_accounts.py`. |
| Persona minting CLI | Pass | 7 personas written; `e2e/.auth/` reported as ignored by git. |
| Vitest | Pass | 6 files, 67 tests; `.e2e.ts` files are not collected. |
| SPA lint | Pass | Includes `e2e/` and `playwright.config.ts`. |
| Production build | Pass | Non-localhost `VITE_API_BASE_URL`; the DevAuth secret is not in the bundle. |
| Playwright | Pass | 15 passed, 1 skipped (theme, USM-20), on two consecutive runs. |
| Offline guard | Pass | A throwaway spec that fetched an `auth0.com` URL failed with "Auth0 or Google request attempted"; the spec was then deleted. |

### Automated (2026-12-26, main checkout, Windows, 5174/8100 dev stack running)

| Check | Result | Notes |
|---|---|---|
| Service pytest | Pass | 198 passed. |
| Persona minting CLI | Pass | 7 personas written; no warnings under `python -W error`. |
| `tsc -p tsconfig.e2e.json` and SPA lint | Pass | `types` now lists `@playwright/test`. |
| Playwright | Pass | 15 passed, 1 skipped (theme, USM-20). Needed `--bypass-lock` on the e2e SPA command: without it Vite refused to start while the 5174 dev server ran. The 5174/8100 processes kept running. |

### Playwright counterparts of A1–A11

Same journeys and mixed seed, on the isolated 8110/5184 stack. The Flo'testa
run of A1–A11 is recorded below.

| Case | Playwright test | Result |
|---|---|---|
| A1 | `baseline-usm25`: organization admin invites a viewer and the row survives reload | Pass |
| A2 | `baseline-usm25`: organization admin changes a member from Viewer to Editor | Pass |
| A3 | `scope-boundaries`: Org A admin lists only Org A members; Org B admin lists only Org B members | Pass |
| A4 | `scope-boundaries`: Org A admin ... cannot reach platform views | Pass |
| A5 | `scope-boundaries`: `nonadmin` and `independent` see the closed dashboard on every admin route | Pass |
| A6 | `organizations`: platform creates, renames, deactivates, and reactivates an organization | Pass |
| A7 | `delegation`: platform appoints and revokes the shared member as Org B administrator | Pass |
| A8 | `independent`: platform onboards an independent person, attaches Org B, and removes it | Pass |
| A9 | `membership-roles-apps`: Org A role and app changes leave Org B unchanged; MultiProcessor stays outside the Org B ceiling | Pass |
| A10 | `scope-boundaries`: platform scope switch clears Org A rows before Org B rows load | Pass |
| A11 | `suspension`: membership suspension in Org A versus account disable | Pass |

### Automated (2026-12-31, main checkout, Windows, Flo'testa session 33)

| Check | Result | Notes |
|---|---|---|
| Service pytest | Pass | 198 passed, 43 of them in `test_usm33_mixed_accounts.py`. |
| Persona minting CLI | Pass | 7 personas written twice; file hash unchanged. |
| Mixed seed preflight | Pass | API on 8100 with `DEV_SEED_PROFILE=mixed` listed Local Dev Org, Org A, and Org B. |
| Blank seed | Pass | Default `org_local` only; Organization admin fixture still landed on `/users`. |
| Unknown seed | Pass | `DEV_SEED_PROFILE=mixd` raised `Unknown DEV_SEED_PROFILE` and exited 1. |
| Auth0 ignores mixed seed | Pass | API started with `AUTH_MODE=auth0` and `DEV_SEED_PROFILE=mixed`; the DevAuth persona token returned 401. |
| Vitest | Pass | 6 files, 67 tests. |
| SPA lint | Pass | Clean, including `e2e/`. |
| Production build | Pass | Non-localhost `VITE_API_BASE_URL`; `DEV_JWT_SECRET` is not in `dist`. |
| Playwright | Pass | 15 passed, 1 skipped (theme, USM-20). 5174/8100 stayed up; 8110/5184 shut down after the run. |
| Git ignore | Pass | `e2e/.auth/personas.json` is ignored and was not staged. |

### Flo'testa and manual cases

Flo'testa session 33 was regenerated and run on 2026-12-27 against the
5174/8100 stack with the mixed seed. No superseded org-first USM cases were
generated. Flo'testa has no Blocked state, so blocked manual cases stay
Pending on the board with a `BLOCKED:` note.

| Case | Result | Notes |
|---|---|---|
| A1 | Pass | Flo'testa: organization admin invites a viewer; the row survives reload. |
| A2 | Pass | Flo'testa: Viewer to Editor persists after reload. |
| A3 | Pass | Flo'testa: Org A admin lists only Org A; Org B admin lists only Org B. |
| A4 | Pass | Flo'testa: Org A admin cannot reach `/people` or `/organizations`; platform API returns 403. |
| A5 | Pass | Flo'testa: `nonadmin` and `independent` see the closed dashboard; admin API returns 403. |
| A6 | Pass | Flo'testa: platform create, deactivate, and reactivate persist after reload. |
| A7 | Pass | Flo'testa: appoint then revoke `dev\|shared` as Org B administrator; membership stays viewer. |
| A8 | Pass | Flo'testa: pinned Google-style subject, duplicate 409, attach and remove Org B membership. |
| A9 | Pass | Flo'testa: Org A role and app changes leave Org B unchanged. |
| A10 | Pass | Flo'testa: platform scope switch from Org A to Org B clears Org A rows. |
| A11 | Pass | Flo'testa: Org A suspension leaves Org B active; disable then enable keeps Org A suspended. |
| M1 | Blocked | Operator Auth0 dashboard check was not run in this pass. |
| M2 | Blocked | Operator Auth0 dashboard check was not run in this pass. |
| M3 | Blocked | Needs an operator Google sign-in with a personal account and no memberships. |
| M4 | Blocked | Needs an operator Google identity with at least one membership. |
| M5 | Blocked | Needs an operator Auth0 session to switch organization and personal context. |
| M6 | Blocked | Needs an operator cancel at Google or Universal Login. |
| M7 | Blocked | Needs an operator Auth0 sign-out through the registered logout URL. |
| M8 | Blocked | Needs an operator Google identity with no grants. |
| M9 | Blocked | `AUTH0_PLATFORM_SUBJECT` is not set, and an operator Auth0 session was not run. |
| M10 | Blocked | Operator Auth0 dashboard check of the MultiProcessor client was not run. |

Record Pass, Fail, or Blocked (with a reason) as each remaining manual case is run.
