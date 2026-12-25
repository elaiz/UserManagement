# USM-30 hosted login verification

These checks are manual. They are separate from `uv run pytest` and any later
CI. Pytest does not prove Auth0 or Google login.

Google proves identity only. Ordinary sign-in never grants administration.
USM-10 copies trusted claims onto Auth0 tokens. USM-19 validates Auth0 access
tokens. A successful Google login still does not grant administration, and the
SPA must not send a Google identity token to the admin API.

Do not record emails, tokens, client secrets, Google secrets, or screenshots
that show secrets.

## Repeatable steps

Use the existing USM Client ID from the ignored `.env`, PKCE, audience
`https://api.usm.elaiz.local`, and `redirect_uri=http://localhost:5174/callback`.
The SPA display name is **UserManagement**. Auth0 Universal Login is the
credential surface. Run the SPA on port 5174 so the registered callback and
logout URLs resolve:

```powershell
cd apps/admin-web
npm run dev
```

Open `http://localhost:5174/`. Confirm the title and heading are
**UserManagement**, then choose **Sign in**. Inspect the authorize request:
`response_type=code`, `code_challenge`, `code_challenge_method=S256`, and no
required `organization` parameter. Confirm credentials, including **Continue
with Google**, appear before any organization prompt. The token request must
not include `client_secret`.

Personas, using only permitted organizations:

1. Personal Google account with **zero** organization memberships. After
   credentials, the user can finish without an organization.
2. Member of one permitted organization. After Google, that organization
   context is available. A Google user who is not a member is not enrolled.
3. Multi-organization member. After Google, the picker lists only that person's
   organizations. Choosing one does not union rights from the other.
4. Cancellation: abort Google or Auth0 login and confirm return without a
   completed session. A `/callback?error=access_denied` visit must stay signed
   out.
5. Sign-out: after a completed login, choose **Sign out**. Auth0 logout must
   use `returnTo=http://localhost:5174`. The signed-out root then routes to
   `/login`. Refresh `/login` and open `/callback`; Universal Login is
   required again.

Negative checks:

- A Google email or domain does not create membership, organization admin, or
  Super Administrator.
- An ordinary signed-in personal or member identity is not treated as
  administration.
- A bare `/callback` visit in a signed-out browser does not create a session.

Dashboard checks:

- USM Login Experience is Both + Prompt for Credentials after save and reopen.
- Still one USM SPA; callbacks, logout, origins, and PKCE unchanged.
- MUL Login Experience unchanged from the pre-story live client (Individuals /
  `organization_usage: deny`). Locate the Native client by Client ID or
  `multiprocessor://callback` if the dashboard name is not **MUL Host (mul)**.
- Google Try Connection succeeds for USM.
- Participating organizations have Google enabled and auto-membership off.

USM-10 copies context claims from trusted `app_metadata.elaiz` assignments.
Google, hosted domain, and email domain must not grant roles, apps, or
`platform:admin`. Claim checks live in
[docs/auth0-usm-10-verification.md](auth0-usm-10-verification.md).

## Results (2026-12-24, development tenant, SPA rework)

Tenant hostname was read from the ignored local `.env`. Client IDs are not
copied here. A follow-up operator run on the same date rechecked SPA Sign in,
cancellation, and the Auth0 dashboard. Interactive Google account passwords
were still unavailable, so persona completion after Google consent remains an
operator step. The Auth0 dashboard still required login, so the saved Login
Experience form and the application list were not reopened.

| Check | Result | Notes |
|---|---|---|
| Existing USM SPA, not a new client | Pass | Public client config for the ignored `.env` USM Client ID uses callback `http://localhost:5174/callback` and lists `google-oauth2`. |
| SPA display name | Pass | Running admin-web title and heading are **UserManagement**. Auth0 application name remains the live dashboard client name. |
| USM credentials before organization | Pass | Authorize without `organization` opens `/u/login` with email and **Continue with Google**. No organization prompt first. |
| USM organization id accepted | Pass | Authorize with the known development organization id is accepted and continues to Google. |
| Port 5173 callback rejected | Pass | Authorize with `http://localhost:5173/callback` returned 403. |
| Root callback allowed | Pass | `redirect_uri=http://localhost:5174` opened the same USM login page. |
| Logout `returnTo` | Pass | `/v2/logout` redirected to `http://localhost:5174`. |
| Google on USM | Pass | Login page offers **Continue with Google**. Dev-keys warning is shown. |
| Auth0 Google developer keys | Pass | Google OAuth redirect is `https://login.us.auth0.com/login/callback`, the developer-keys callback, not the tenant callback. |
| Production Google Web credentials | Not applied | Documented only. No Google secret was written to git. |
| MUL Login Experience unchanged by this story | Pass | Native client still opens Universal Login without an organization. Authorize with a well-formed `organization` id is rejected: `parameter organization is not allowed for this client`. That error is Auth0 `organization_usage: deny` (Individuals). USM-9 recorded `require` in the manifest; the live client was already deny. This story did not PATCH the MUL client. |
| Vite 5174 origin | Pass | `http://localhost:5174/` serves **UserManagement** with **Sign in**. |
| SPA PKCE authorize | Pass | SPA **Sign in** started authorize on the development tenant with `response_type=code`, a `code_challenge`, `code_challenge_method=S256`, `redirect_uri=http://localhost:5174/callback`, audience `https://api.usm.elaiz.local`, no `organization`, and no `client_secret`. |
| Bare `/callback` | Pass | A signed-out visit to `/callback` showed an incomplete-callback error and did not create a session. |
| Callback cancel query | Pass | `/callback?error=access_denied` stayed signed out and did not create a session. |
| Google authorize without organization | Pass | Universal Login after SPA **Sign in** showed email/password and **Continue with Google** before any organization prompt. Consent was not completed in this run. |
| Personal Google login completes with no org | Operator | Needs a Google account with zero memberships. Follow-up SPA **Sign in** reached Google identifier; no Google password was available, so consent was not completed. |
| Single-organization member | Operator | Needs an invited member of **Cubicle Ninja**. Auto-membership must stay off. Google passwords were not available in the follow-up run. |
| Multi-organization member | Operator | Needs a second organization and an explicit member. Do not enable auto-membership to create that fixture. Google passwords were not available in the follow-up run. |
| Cancellation | Pass | After SPA **Sign in**, Universal Login appeared. Aborting Auth0 login returned to `http://localhost:5174/` with **Sign in** and no session. Aborting **Continue with Google** from the Google identifier page returned to Auth0 login; the SPA still showed **Sign in**. |
| Sign-out then revisit | Operator | Needs a completed Google login, then SPA **Sign out**, then `/` and `/callback`. Google consent was not completed in the follow-up run. |
| Non-member not auto-enrolled | Operator | Confirm Membership On Authentication is off on **Cubicle Ninja**. Dashboard reopen was blocked by Auth0 login again in the follow-up run. |
| Google identity is not administration | Pass (policy) | Claims contract and API still deny organization admin without `org_id` and deny platform privilege without `platform:admin` plus a server-side grant. USM-19 JWT validation authenticates Auth0 tokens; it does not grant administration from Google sign-in. Signed-in SPA state does not unlock admin actions without admin claims. |
| Dashboard reopen of saved Both / Prompt for Credentials | Indirect | Public authorize behavior matches Both + Prompt for Credentials. Follow-up Management API list/read returned 401 without a deployment token. The Auth0 dashboard redirected to login, so the USM client form was not reopened. |
| One USM SPA only | Indirect | Known Client ID still serves the USM URLs. Application list was not readable without Management API access. Follow-up dashboard login was required. |

Operator follow-up before the story is closed:

1. Reopen **Cubicle Ninja User Management** in the Auth0 dashboard. Confirm
   Login Experience is still **Both** and **Prompt for Credentials**, then
   change the dashboard-reopen row from Indirect to Pass.
2. Open **Applications → Applications** and confirm exactly one SPA named
   **Cubicle Ninja User Management**, then change the one-SPA row from
   Indirect to Pass.
3. Use Google **Try** on the USM connection.
4. Confirm **Membership On Authentication** is off on **Cubicle Ninja**, then
   mark **Non-member not auto-enrolled**.
5. Complete the three Google personas (zero-membership personal account,
   single-org invited member, multi-org member) from SPA **Sign in**, then a
   full **Sign out** after a completed Google login, then mark **Sign-out then
   revisit**. Cancellation after SPA **Sign in** already passed in the
   follow-up run.

Keep results redacted. Do not record emails, tokens, or secrets.
