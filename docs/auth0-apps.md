# Auth0 development registration (USM-9, login policy USM-30, claims USM-10)

[`auth0/tenant.yaml`](../auth0/tenant.yaml) defines the intended settings for one
development tenant shared by USM and MUL. It contains no tenant credentials or
generated IDs. Registration is complete only after the settings are applied and
verified in Auth0.

USM-9 registered the applications. USM-30 sets USM login policy and Google
sign-in, and the admin-web SPA now starts Authorization Code + PKCE login,
handles `/callback`, and signs out. USM-10 adds Organizations fixtures and the
post-login Action that copies context-specific claims. USM-19 validates Auth0
JWTs in the API, gates the SPA dashboard, and finishes logout through `/login`.
It does not change the Native MUL client's login policy.

## Dashboard settings

Under **Applications → APIs**, register **USM Admin API** with identifier
`https://api.usm.elaiz.local` and signing algorithm **RS256**. The identifier is
the exact access-token audience, not the API's listening address. Leave the
separate `https://api.mul.elaiz.local` API for the MUL gateway.

Under **Applications → Applications**, use the existing public clients. Match
them by Client ID in the ignored root `.env`, not by an older name. Do not
register a duplicate client.

| [Product id](auth0-claims.md#app-identifiers) | Auth0 application name | Application type |
|---|---|---|
| `usm` | Cubicle Ninja User Management | Single Page Application |
| `mul` | Cubicle Ninja MultiProcessor | Native |

The SPA display name is **UserManagement**. That is the HTML title and heading
rendered by [admin-web](../apps/admin-web/index.html). The Auth0 application
name above is the dashboard client name and must not replace the SPA display
name. Older docs used **USM Admin (usm)** and **MUL Host (mul)**; do not rename
the live clients again, because Deploy CLI matches by name.

For both, set **Token Endpoint Authentication Method** to **None** and enable
only **Authorization Code**. The clients must use PKCE, not a client secret.
The USM client must stay OIDC-conformant so Auth0 can prompt for credentials
before an organization. The SPA never ships a `client_secret`.

### USM Login Experience (USM-30)

On **Cubicle Ninja User Management** only, open **Login Experience** and save:

| Dashboard field | Value | Manifest field |
|---|---|---|
| Type of Users | **Both** | `organization_usage: allow` |
| Login Flow | **Prompt for Credentials** | `organization_require_behavior: post_login_prompt` |

People sign in first, including with Google, and choose an organization only
when membership requires it. Do not use **Business Users** or **Prompt for
Organization** on this SPA. Re-open the client after save and confirm the values
stuck.

The tenant still needs Organizations and Universal Login. A personal account
with no memberships can finish without an organization. An organization context
requires an enabled connection and an existing member. The manifest does not
create organizations, grant memberships, or enroll people from an email domain.

### MUL Login Experience

USM-30 does not change the Native MUL client. Leave its saved Login Experience
as it is. Locate it in the dashboard by Client ID or callback
`multiprocessor://callback` if the live name is **Cubicle Ninja MultiProcessor**
rather than **MUL Host (mul)**.

USM-9 wrote `organization_usage: require` and
`organization_require_behavior: pre_login_prompt` into an earlier manifest,
matching the Business Users / Prompt for Organization instructions of that
story. The live Native client currently uses Auth0 **Individuals**
(`organization_usage: deny`). On the development tenant, an authorize
request that includes `organization` is rejected with **parameter organization
is not allowed for this client**. USM-30 records that live `deny` in the
manifest so a later import cannot rewrite MUL to the stale USM-9 `require`
value. Do not PATCH the MUL client in this story. QA for “MUL unchanged” must
compare against that live Individuals / `deny` policy, not the stale USM-9
`require` / `pre_login_prompt` values.

### USM URLs

For **Cubicle Ninja User Management**, use these URLs for the
[Vite development server](../apps/admin-web/vite.config.ts):

| Application setting | Value |
|---|---|
| Allowed Callback URLs | `http://localhost:5174/callback`, `http://localhost:5174` |
| Allowed Logout URLs | `http://localhost:5174` |
| Allowed Web Origins | `http://localhost:5174` |
| Allowed Origins (CORS) | `http://localhost:5174` |

The SPA uses `http://localhost:5174/callback` as its `redirect_uri` and handles
that route with PKCE. The root URL remains allowed for redirects and is the
logout `returnTo`. After logout, the SPA sends a signed-out browser to
`/login`. Don't add `/login` to Auth0 logout URLs unless that path is also
registered. Don't add port 5173 or wildcards. Production needs its own
approved HTTPS URLs, not localhost entries.

For the Native MUL client, save `multiprocessor://callback` under
**Allowed Callback URLs** as a Native PKCE placeholder until MUL selects its
desktop sign-in flow. Registration alone does not configure a desktop URI
handler.

## Google social connection (USM-30)

Google proves identity only. A Google account, email, or hosted domain never
grants organization membership, organization admin, or `platform:admin`. See
[docs/auth0-claims.md](auth0-claims.md).

1. Under **Authentication → Social**, open **Google / Gmail** (`google-oauth2`).
   Enable it for **Cubicle Ninja User Management**.
2. On each participating organization, including **Cubicle Ninja**, enable
   Google. Leave **Membership On Authentication**
   (`assign_membership_on_login`) **off**. Members must already be invited.
   Do not turn on domain-based auto-join to manufacture a test member.
3. Use **Try** on the Google connection and confirm profile and email return.
   Do not save tokens, client secrets, or screenshots that show secrets.

### Development vs production Google credentials

| Tenant | Google credentials | Auth0 / Google callback |
|---|---|---|
| Development | Auth0 developer keys are acceptable | Google returns to Auth0, not to localhost |
| Production | Operator-owned Google OAuth **Web** client | `https://<AUTH0_DOMAIN>/login/callback`, or the custom domain equivalent |

Auth0 developer keys are for this free/dev tenant only. They show Auth0
branding, cannot use a custom domain, and break SSO, MFA, `prompt=none`, and
federated logout. Production must store the Google client secret only in Auth0,
never in git, the SPA, or test evidence.

For a production Google Web client, set Authorized JavaScript origin to
`https://<AUTH0_DOMAIN>` and Authorized redirect URI to
`https://<AUTH0_DOMAIN>/login/callback`. The SPA callback remains
`http://localhost:5174/callback` in development; it is not the Google provider
callback.

Deploy CLI import in this repo stays limited to `clients` and `resourceServers`.
Configure Google in the dashboard. Do not put Google secrets in
[`auth0/tenant.yaml`](../auth0/tenant.yaml).

## Apply and verify

Use the dashboard settings above **or** import the manifest with the
[Auth0 Deploy CLI](https://auth0.com/docs/deploy-monitor/deploy-cli-tool/configure-the-deploy-cli).
Check for existing clients by **live name and Client ID** first: an import can
update matching resources or create a duplicate if the name does not match.
Stop if a match belongs to another app or the same app already exists under a
different name.

If the live USM client name is still **USM Admin (usm)**, rename it to
**Cubicle Ninja User Management** in the dashboard before running the CLI
import. Auth0 Deploy CLI matches clients by name; importing the updated
manifest against the old name creates a second SPA. Do the same for MUL if the
live Native client is still named **MUL Host (mul)**: rename it to
**Cubicle Ninja MultiProcessor** before import. Confirm each live Client ID
still matches the ignored root `.env`. After those live names are in place, do
not rename them again in later stories.

For the CLI, use a clean PowerShell session at the repo root. Supply the
development tenant hostname as `AUTH0_DOMAIN` and a short-lived deployment
`AUTH0_ACCESS_TOKEN` via your secret manager. Don't load the app's `.env`:
`AUTH0_AUDIENCE` there is for USM, not the deployment tool.

```powershell
$env:AUTH0_INCLUDED_ONLY = '["clients","resourceServers"]'
$env:AUTH0_ALLOW_DELETE = 'false'
npx.cmd --yes auth0-deploy-cli@9.6.0 import -i auth0/tenant.yaml --dry-run --interactive
```

1. Apply only if the preview targets the intended tenant and updates the
   existing USM SPA and MUL Native clients plus the USM API. Exit if the
   preview would create a second SPA or change anything else.
2. Reopen the resources in the dashboard. Verify the identifier, client types,
   USM Both / Prompt for Credentials policy, unchanged MUL Login Experience, and
   URL lists above. Record the tenant hostname and both names and distinct
   generated Client IDs in the ticket, never secrets.
   Client IDs do not replace `usm` and `mul` in the [claims](auth0-claims.md).
3. Set `AUTH0_DOMAIN` in the ignored root `.env` to the tenant hostname only,
   without scheme or path. Keep `AUTH0_AUDIENCE=https://api.usm.elaiz.local`.
   Set `AUTH0_USM_CLIENT_ID` to the Cubicle Ninja User Management Client ID and
   `AUTH0_MUL_CLIENT_ID` to the Cubicle Ninja MultiProcessor Client ID.
   Leave local dashboard practice on `AUTH_MODE=dev`. With `AUTH_MODE=auth0`
   and `AUTH0_DOMAIN` set, the API validates Auth0 access tokens. Deploy the
   USM-10 post-login Action from
   [docs/auth0-post-login-action.js](auth0-post-login-action.js).
   Manual JWT and SPA checks are in
   [docs/auth0-usm-19-verification.md](auth0-usm-19-verification.md).

The SPA reads those same public values from the repo-root `.env` through Vite.
Restart `npm run dev` after changing them. The browser bundle must not contain
a client secret, Google secret, or DevAuth signing secret.

The SPA stores Auth0 tokens in `localStorage` (`cacheLocation="localstorage"`)
so a signed-in session survives tab reloads and browser restarts. That
persistence is a trade-off: XSS on the SPA origin could read those tokens. No
client secret is stored there. Google sign-in still does not grant
administration.

Use the [publish checklist](auth0-publish-checklist.md) before inviting real
people. Record USM-30 hosted-login checks in
[docs/auth0-usm-30-verification.md](auth0-usm-30-verification.md).

## Super Administrator bootstrap (USM-29)

USM-29 documents operator bootstrap in the Auth0 dashboard. USM-30 changes USM
login policy and Google sign-in; it still does not assign Super Administrator
from a Google login.

In the development tenant:

1. Under **Applications → APIs → USM Admin API → Permissions**, add
   `platform:admin` with a short description such as "Super Administrator".
2. Under **User Management → Roles**, create **Super Administrator**. Enable
   `platform:admin` plus `admin:users`, `admin:roles`, and `admin:apps` on the
   USM Admin API. Do not treat this role as an organization `admin`.
3. Assign **Super Administrator** only to the initial operator identity. Record
   the Auth0 `user_id` (the same `sub` the API will see) in the ticket, never
   secrets.
4. Create the matching server-side assignment for that `sub`. Local
   `AUTH_MODE=dev` seeds `dev|platform` only when `org_local` is present.
   Local `AUTH_MODE=auth0` may set `AUTH0_PLATFORM_SUBJECT` to the operator
   `sub` so the in-memory store grants that identity. Production wiring lands
   with later Management API work (USM-12+).
5. Confirm the operator can obtain a no-organization token that includes
   `platform:admin` and omits `org_id` after the USM-10 Action is deployed.
   Choosing an organization must suppress `platform:admin`. Until live Auth0
   tokens are checked, local `DEV_PLATFORM_TOKEN` remains the API fixture.

To revoke Super Administrator authority, remove the Auth0 role assignment
**and** the server-side grant, then confirm platform routes return 403. Invite
and role APIs cannot perform this bootstrap.

## Organizations, fixtures, and the post-login Action (USM-10)

USM-10 enables context-specific claims. Tokens describe the current personal,
organization, or platform session. They never union rights from every
organization a person belongs to. Keep the existing **Cubicle Ninja**
organization. Do not reuse it as the `elaiz-dev` fixture. Do not PATCH the MUL
Native client.

Dashboard secrets, passwords, live JWTs, and refresh tokens stay out of git.

### Organizations

1. Confirm **Organizations** are enabled on the development tenant.
2. Create organization name `elaiz-dev`, display name **Elaiz Dev**.
3. Create a second organization name `elaiz-dev-b`, display name **Elaiz Dev B**.
4. On both new organizations, enable the Database connection and **Google**.
   Leave **Membership On Authentication** (`assign_membership_on_login`) **off**.
   Do not auto-join by email domain.

Record generated `org_…` ids in the ticket or in redacted verification notes.
The id is not a secret, but do not paste tokens next to it. Do not commit live
JWTs.

### Fixture matrix

Create these Auth0 users in the operator secret store. Passwords never go in
git. The `elaiz-dev` admin is **not** a Super Administrator.

| Fixture | Membership | `app_metadata.elaiz` intent |
|---|---|---|
| Elaiz Dev admin | member of `elaiz-dev` | that org: `status: active`, role `admin`, apps `usm` and `mul` |
| Second-org member | member of `elaiz-dev-b` (may be the same person as the Elaiz Dev admin) | that org: `status: active`, role `editor` (not `admin` or `viewer`), and only that org's apps |
| Independent account | zero memberships | `personal` without admin grants; `platform_granted: false` |
| Platform operator | USM-29 Super Administrator bootstrap | no-organization login; set `platform_granted: true` **and** assign tenant role **Super Administrator**. The Action copies `platform:admin` when either Auth0 signal is present; the API still requires the server-side grant |

Write scoped `app_metadata.elaiz` as documented in
[auth0-claims.md](auth0-claims.md#scoped-assignment-storage). If a user still
has flat `roles` / `apps`, rewrite those fields; the Action ignores them.

Auth0 organization member roles may be assigned as a dashboard convenience.
The Action still reads grants from `app_metadata.elaiz`. If they diverge, the
metadata assignment wins, including a deny when the assignment is missing or
inactive.

### Deploy the Action

Deploy CLI import in this repo stays limited to `clients` and `resourceServers`.
Configure the Action in the dashboard:

1. **Actions → Library → Build Custom**. Trigger: **Login / Post Login**.
2. Name it so operators can recognize the USM claims Action.
3. Paste the contents of
   [docs/auth0-post-login-action.js](auth0-post-login-action.js). Do not add
   secrets.
4. Deploy the Action, then **Actions → Flows → Login** and drag it into the
   post-login flow. Apply.
5. Keep the dashboard source identical to git.

The Action writes `https://elaiz.app/roles`, `permissions`, `apps`, and
optional `org_id` on the access token and ID token. Personal and platform
sessions omit `org_id`. Google sign-in still proves identity only.

Manual claim checks are in
[docs/auth0-usm-10-verification.md](auth0-usm-10-verification.md).
