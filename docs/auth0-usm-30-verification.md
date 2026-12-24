# USM-30 hosted login verification

These checks are manual. They are separate from `uv run pytest` and any later
CI. Pytest does not prove Auth0 or Google login.

Google proves identity only. Ordinary sign-in never grants administration.
Until USM-10 copies trusted claims and USM-19 validates Auth0 JWTs, a successful
Google login still cannot call the admin API. `AUTH_MODE=auth0` continues to
fail closed.

Do not record emails, tokens, client secrets, Google secrets, or screenshots
that show secrets.

## Repeatable steps

Use the existing USM Client ID from the ignored `.env`, PKCE, audience
`https://api.usm.elaiz.local`, and `redirect_uri=http://localhost:5174/callback`.
USM-19 screens are not required. Auth0 Universal Login is the surface under
test. Run the SPA on port 5174 so the registered callback and logout URLs
resolve:

```powershell
cd apps/admin-web
npm run dev
```

Start authorize without an `organization` parameter. Confirm credentials,
including **Continue with Google**, appear before any organization prompt.

Personas, using only permitted organizations:

1. Personal Google account with **zero** organization memberships. After
   credentials, the user can finish without an organization.
2. Member of one permitted organization. After Google, that organization
   context is available. A Google user who is not a member is not enrolled.
3. Multi-organization member. After Google, the picker lists only that person's
   organizations. Choosing one does not union rights from the other.
4. Cancellation: abort Google or Auth0 login and confirm return without a
   completed session.
5. Sign-out: Auth0 logout with `returnTo=http://localhost:5174`. Confirm a later
   visit requires login again.

Negative checks:

- A Google email or domain does not create membership, organization admin, or
  Super Administrator.
- An ordinary signed-in personal or member identity is not treated as
  administration.

Dashboard checks:

- USM Login Experience is Both + Prompt for Credentials after save and reopen.
- Still one USM SPA; callbacks, logout, origins, and PKCE unchanged.
- MUL Login Experience unchanged from the pre-story value.
- Google Try Connection succeeds for USM.
- Participating organizations have Google enabled and auto-membership off.

USM-10 must copy context claims from trusted assignments. Google, hosted
domain, and email domain must not grant roles, apps, or `platform:admin`.
USM-19 will add SPA login and logout against this same client and policy.
USM-30 does not add `@auth0/auth0-react` or a `/callback` route.

## Results (2026-12-24, development tenant)

Tenant hostname was read from the ignored local `.env`. Client IDs are not
copied here. Interactive Google account passwords were not available in this
run, so persona completion after Google consent is still an operator step.

| Check | Result | Notes |
|---|---|---|
| Existing USM SPA, not a new client | Pass | Public client config for the ignored `.env` USM Client ID uses callback `http://localhost:5174/callback` and lists `google-oauth2`. |
| SPA display name | Pass | Universal Login title is **Cubicle Ninja User Management**. |
| USM credentials before organization | Pass | Authorize without `organization` opens `/u/login` with email and **Continue with Google**. No organization prompt first. |
| USM organization id accepted | Pass | Authorize with the known development organization id is accepted and continues to Google. |
| Port 5173 callback rejected | Pass | Authorize with `http://localhost:5173/callback` returned 403. |
| Root callback allowed | Pass | `redirect_uri=http://localhost:5174` opened the same USM login page. |
| Logout `returnTo` | Pass | `/v2/logout` redirected to `http://localhost:5174`. |
| Google on USM | Pass | Login page offers **Continue with Google**. Dev-keys warning is shown. |
| Auth0 Google developer keys | Pass | Google OAuth redirect is `https://login.us.auth0.com/login/callback`, the developer-keys callback, not the tenant callback. |
| Production Google Web credentials | Not applied | Documented only. No Google secret was written to git. |
| MUL Login Experience unchanged by this story | Pass | Native client still has Google and password on Universal Login. Authorize with `organization` is rejected: `parameter organization is not allowed for this client`. That error is Auth0 `organization_usage: deny` (Individuals). USM-9 recorded `require` in the manifest; the live client was already deny. This story did not PATCH the MUL client. |
| Vite 5174 callback/logout origin | Pass | `http://localhost:5174/` and `http://localhost:5174/callback` returned 200 with the hello page title **UserManagement**. Logout `returnTo` resolved to that origin. |
| Google authorize without organization | Pass | `connection=google-oauth2` without an organization started Google sign-in. Consent was not completed in this run. |
| Callback cancel query | Partial | `/callback?error=access_denied` still served the hello page. The SPA does not yet handle Auth0 callback errors (USM-19). |
| Personal Google login completes with no org | Operator | Needs a Google account with zero memberships. Passwords were not available in this run. |
| Single-organization member | Operator | Needs an invited member of **Cubicle Ninja**. Auto-membership must stay off. Passwords were not available in this run. |
| Multi-organization member | Operator | Needs a second organization and an explicit member. Do not enable auto-membership to create that fixture. Passwords were not available in this run. |
| Cancellation | Pass | Started **Continue with Google**, then used the browser Back control before Google consent. Auth0 returned to `/u/login`. No `code` reached `http://localhost:5174/callback`. |
| Sign-out then revisit | Partial | Logout `returnTo` works, and a later authorize without a completed Google login opens `/u/login` again. Full session clear after a completed Google login still needs an interactive sign-in. |
| Non-member not auto-enrolled | Operator | Confirm Membership On Authentication is off on **Cubicle Ninja**. Dashboard reopen was blocked by Auth0 login in this run. |
| Google identity is not administration | Pass (policy) | Claims contract and API still deny organization admin without `org_id` and deny platform privilege without `platform:admin` plus a server-side grant. API Auth0 mode remains fail-closed. |
| Dashboard reopen of saved Both / Prompt for Credentials | Indirect | Public authorize behavior matches Both + Prompt for Credentials. Management API list/read returned 401 without a deployment token. The Auth0 dashboard redirected to login, so the USM client form was not reopened in this run. |
| One USM SPA only | Indirect | Known Client ID still serves the USM URLs. Application list was not readable without Management API access. Dashboard login was required. |

Operator follow-up before the story is closed:

1. Reopen **Cubicle Ninja User Management** in the Auth0 dashboard. Confirm
   Login Experience is still **Both** and **Prompt for Credentials**, then
   change the dashboard-reopen row from Indirect to Pass.
2. Confirm there is still one USM SPA, then change that row from Indirect to
   Pass.
3. Use Google **Try** on the USM connection.
4. Confirm **Membership On Authentication** is off on **Cubicle Ninja**, then
   mark **Non-member not auto-enrolled**.
5. Complete the three Google personas (zero-membership personal account,
   single-org invited member, multi-org member) and a full sign-out after a
   completed Google login, then mark **Sign-out then revisit**.

Keep results redacted. Do not record emails, tokens, or secrets.
