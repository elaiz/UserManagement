# Auth0 development registration (USM-9)

[`auth0/tenant.yaml`](../auth0/tenant.yaml) defines the intended settings for one
development tenant shared by USM and MUL. It contains no tenant credentials or
generated IDs. Registration is complete only after the settings are applied and
verified in Auth0.

## Dashboard settings

Under **Applications → APIs**, register **USM Admin API** with identifier
`https://api.usm.elaiz.local` and signing algorithm **RS256**. The identifier is
the exact access-token audience, not the API's listening address. Leave the
separate `https://api.mul.elaiz.local` API for the MUL gateway.

Under **Applications → Applications**, register these two public clients:

| [Product id](auth0-claims.md#app-identifiers) | Application name | Application type |
|---|---|---|
| `usm` | USM Admin (usm) | Single Page Application |
| `mul` | MUL Host (mul) | Native |

For both, set **Token Endpoint Authentication Method** to **None** and enable
only **Authorization Code**. The clients must use PKCE, not a client secret.
Under **Login Experience**, choose **Business Users** and **Prompt for Organization**.
This requires an organization even when the client doesn't supply one. The
tenant needs Organizations and Universal Login; an organization with an enabled
connection and a member is required to test sign-in. The manifest doesn't create
organizations or grant memberships.

For **USM Admin (usm)**, use these URLs for the
[Vite development server](../apps/admin-web/vite.config.ts):

| Application setting | Value |
|---|---|
| Allowed Callback URLs | `http://localhost:5174/callback`, `http://localhost:5174` |
| Allowed Logout URLs | `http://localhost:5174` |
| Allowed Web Origins | `http://localhost:5174` |
| Allowed Origins (CORS) | `http://localhost:5174` |

The SPA can use `http://localhost:5174/callback` as its `redirect_uri` once it
handles that route. The root URL remains allowed for redirects and is the logout
`returnTo`. Don't add port 5173 or wildcards. Production needs its own approved
HTTPS URLs, not localhost entries.

For **MUL Host (mul)**, save `multiprocessor://callback` under **Allowed Callback
URLs** as a Native PKCE placeholder until MUL selects its desktop sign-in flow.
Registration alone does not configure a desktop URI handler.

## Apply and verify

Use the dashboard settings above **or** import the manifest with the
[Auth0 Deploy CLI](https://auth0.com/docs/deploy-monitor/deploy-cli-tool/configure-the-deploy-cli).
Check for existing clients by name and APIs by identifier first: an import can
update matching resources. Stop if a match belongs to another app or the same
app already exists under a different name.

For the CLI, use a clean PowerShell session at the repo root. Supply the
development tenant hostname as `AUTH0_DOMAIN` and a short-lived deployment
`AUTH0_ACCESS_TOKEN` via your secret manager. Don't load the app's `.env`:
`AUTH0_AUDIENCE` there is for USM, not the deployment tool.

```powershell
$env:AUTH0_INCLUDED_ONLY = '["clients","resourceServers"]'
$env:AUTH0_ALLOW_DELETE = 'false'
npx.cmd --yes auth0-deploy-cli@9.6.0 import -i auth0/tenant.yaml --dry-run --interactive
```

1. Apply only if the preview targets the intended tenant and shows no changes
   beyond the two clients and USM API. Exit if anything else would change.
2. Reopen the resources in the dashboard. Verify the identifier, client types,
   organization prompts and URL lists above. Record the tenant hostname and both
   names and distinct generated Client IDs in the ticket, never secrets.
   Client IDs do not replace `usm` and `mul` in the [claims](auth0-claims.md).
3. Set `AUTH0_DOMAIN` in the ignored root `.env` to the tenant hostname only,
   without scheme or path. Keep `AUTH0_AUDIENCE=https://api.usm.elaiz.local`.
   Set `AUTH0_USM_CLIENT_ID` to the USM Admin Client ID and `AUTH0_MUL_CLIENT_ID`
   to the MUL Host Client ID.
   Leave local practice on `AUTH_MODE=dev`; registration alone doesn't enable
   SPA login or API token validation. The post-login Action (USM-10) and service
   Management API integration (USM-12+) are separate work.

## Super Administrator bootstrap (USM-29)

USM-29 documents operator bootstrap in the Auth0 dashboard. It does not change
[`auth0/tenant.yaml`](../auth0/tenant.yaml); login policy remains USM-30.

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
   `AUTH_MODE=dev` seeds `dev|platform` only when `org_local` is present;
   production wiring lands with later Management API work (USM-12+).
5. Confirm the operator can obtain a token that includes `platform:admin` and
   omits `org_id` once the post-login Action from USM-10 is in place. Until
   then, local `DEV_PLATFORM_TOKEN` is the documented fixture.

To revoke Super Administrator authority, remove the Auth0 role assignment
**and** the server-side grant, then confirm platform routes return 403. Invite
and role APIs cannot perform this bootstrap.
