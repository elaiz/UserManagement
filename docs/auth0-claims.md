# Auth0 claim, role, and app-id schema

This document is the locked contract for Auth0 token claims used by UserManagement (USM) and MultiProcessor2 (MUL). Both products must interpret a signed-in person the same way. **Do not invent different claim URLs, role names, or app ids.**

Copy or link this file from MultiProcessor2 when that repo exists, so MUL and USM stay on one schema.

USM-7 published this contract. USM-29 made `org_id` optional and defined `platform:admin`. USM-30 changes USM hosted login policy and Google sign-in; it does not change these claim URLs. Google sign-in still never grants platform privilege. **USM-10** implements the post-login Action that copies context-specific claims from trusted assignments. See [`docs/auth0-post-login-action.js`](auth0-post-login-action.js).

## Token claims

Custom namespace: `https://elaiz.app/`

| Claim | Type | Example | Meaning |
|-------|------|---------|---------|
| `https://elaiz.app/roles` | string[] | `["admin"]` | viewer, editor, or admin for the **active** organization membership, or for an authorized personal assignment when `org_id` is omitted |
| `https://elaiz.app/permissions` | string[] | `["admin:users","host:apps"]` | Fine-grained permissions for the active context |
| `https://elaiz.app/apps` | string[] | `["usm","mul"]` | Products this person may open in the active context |
| `https://elaiz.app/org_id` | string (optional) | `org_test` | Auth0 Organization id for the active membership. Omit for a personal session or a platform Super Administrator session |
| `aud` (USM API) | string | `https://api.usm.elaiz.local` | Audience user-admin-service validates |
| `aud` (MUL API) | string | `https://api.mul.elaiz.local` | Audience MUL gateway will validate later |

`org_id` is no longer required on every token. A missing organization never grants platform authority. Auth0 organization ids use the generated `org_…` form, never the organization display name. The claim URL stays `https://elaiz.app/org_id`.

The post-login Action writes these four custom claims on the **access token** and copies the same four onto the **ID token** so later SPA work can read context. Auth0 may also emit a built-in `permissions` claim when RBAC is enabled. Consumers of USM and MUL must use the namespaced `https://elaiz.app/permissions` claim. Do not union Auth0 RBAC permissions across organization roles and the tenant Super Administrator role.

## App identifiers

| Id | Display label | Product | Client type |
|----|---------------|---------|-------------|
| `usm` | UserManagement | UserManagement admin website | Auth0 SPA |
| `mul` | MultiProcessor | MultiProcessor2 Windows desktop host | Auth0 Native |

`usm` and `mul` are the only values the admin app-grant APIs accept; any other value (including different casing such as `MUL`) returns 422. See [API changes for USM-16](api-usm-16.md).

Future products add a new short id in this table. Do not reuse `usm` or `mul`. **A new app id must be registered in this table before the API allow-list (`AppId` in `domain/types.py`) is extended.** MUL and the post-login Action read the same ids.

## Roles and permissions

| Role | Permissions granted |
|------|---------------------|
| `viewer` | none of `admin:*` (may still have `host:apps` if `mul` is granted) |
| `editor` | `media:submit`; `host:apps` if `mul` granted |
| `admin` | `admin:users`, `admin:roles`, `admin:apps`, plus editor permissions |

`https://elaiz.app/apps` is independent of role: an admin might have no `mul`; a viewer might have `mul`.

Organization roles stay `viewer`, `editor`, and `admin`. **`platform:admin` is not a role.** It is a permission on `https://elaiz.app/permissions`. Auth0 dashboard role names such as Admin / Editor / Viewer / Super Administrator must be mapped to these contract values. Super Administrator never appears in `https://elaiz.app/roles`.

## Identities, memberships, and personal accounts

One identity (`sub`) may have:

- zero memberships — independent / personal account
- one membership
- multiple memberships, each with its own status, roles, and application grants

Effective organization permissions come only from the **verified active membership** named by the token `org_id`. Rights from other memberships are never unioned. No active organization means no organization authority. An ordinary personal identity cannot administer users.

The server also denies inactive memberships and inactive organizations, even when the token still carries admin claims.

Existing single-organization records remain valid: each current user row maps to one identity plus one membership with the same id, email, organization, roles, apps, and status.

Invite APIs do not attach a second membership by matching an unverified email. An existing email returns 409. Multi-membership attach and remove (USM-31) target the identity explicitly by `user_id` and never touch `elaiz.personal`; see [API changes for USM-31](api-usm-31.md).

## Scoped assignment storage

Auth0 Organizations have no per-member metadata object. Store context-specific grants in server-managed `app_metadata`. Users cannot edit `app_metadata`. Do not read `user_metadata`. Do not derive roles from Google, another connection, an email address, or an email domain.

Later Management API work (USM-12+) must write this shape:

```json
{
  "elaiz": {
    "personal": { "status": "active", "roles": ["viewer"], "apps": ["usm"] },
    "organizations": {
      "org_xxxxxxxx": { "status": "active", "roles": ["admin"], "apps": ["usm", "mul"] }
    },
    "platform_granted": false
  }
}
```

Rules:

- Keys under `organizations` are Auth0 organization ids (`org_…`).
- `status` must be `active` for that context to receive grants. `invited`, `disabled`, missing, or any other value yields empty `roles`, `permissions`, and `apps`.
- Organization sessions read **only** `elaiz.organizations[event.organization.id]`.
- Personal and platform sessions read **only** `elaiz.personal` for roles and apps.
- `platform_granted: true` is the Auth0-side copy of the separately provisioned platform assignment. On a no-organization login the Action copies `platform:admin` when this flag is true **or** the tenant Super Administrator role is present. The API still requires its own server-side grant (`PlatformPrivilegePort.is_granted`) in addition to the token claim.
- Never copy leftover flat `app_metadata.roles` or `app_metadata.apps` onto a token.
- Role writes go through `replace_scoped_roles` (USM-15) and app writes go through `replace_scoped_apps` (USM-16) in `adapters/auth0/app_metadata.py`. Each replaces one scope's list and never writes the flat fields.

### Migration from flat `app_metadata.roles` / `apps`

The original USM-10 sketch stored one global `{ "roles": [...], "apps": [...] }` object. That model is unsafe once a person can belong to more than one organization, because it unions rights.

Operators must rewrite each existing user into `app_metadata.elaiz` before relying on production tokens:

1. Create one `organizations[org_id]` entry per real membership, using that membership's roles, apps, and status.
2. Put independent / personal grants under `personal` only when those grants are authorized for a no-organization session.
3. Set `platform_granted` only for the provisioned Super Administrator identity.
4. Delete the flat `roles` and `apps` fields after the rewrite.

Do **not** copy a flat global grant onto every membership, even when the user currently has exactly one organization. The Action ignores the flat fields.

## Context selection

The post-login Action chooses one context per token:

| Session | How it starts | `org_id` | Grants |
|---------|----------------|----------|--------|
| Organization | Authorize with `organization=<org_id>`, or the user picks that organization after credentials | Auth0 `event.organization.id` | Only that organization's active assignment |
| Personal | No organization selected; identity has no platform privilege | omitted | Only `elaiz.personal` when that assignment is active |
| Platform Super Administrator | No organization selected, and (`platform_granted` is true or the tenant **Super Administrator** role is present) | omitted | `platform:admin`, plus any authorized personal grants. Organization membership grants are not copied |

The Action issues `platform:admin` with **OR** on those two Auth0-visible signals. That is claim copy, not API trust. Super Administrator authority is trusted by the API only when the token includes `platform:admin` **and** the server has a separately provisioned assignment for the same `sub`. A user who has only the Auth0 Super Administrator role, with bootstrap incomplete, can therefore receive a `platform:admin` token that the API rejects until `PlatformPrivilegePort.is_granted` is true. A missing organization never implies platform access.

A Super Administrator who also belongs to an organization must sign in **without** selecting an organization to receive `platform:admin`. Choosing an organization returns only that membership and suppresses `platform:admin`.

Missing, inactive, or mismatched organization assignments still issue a login token. The Action sets `org_id` to the verified organization id and emits empty grants. It never substitutes another organization's rights. The API then denies the session on live membership checks.

Personal sessions never fall back to the last organization, `app_metadata.org_id`, or the first membership.

## Platform privilege (`platform:admin`)

Super Administrator authority is trusted only when **both** are true:

1. The token includes `platform:admin` in `https://elaiz.app/permissions`.
2. The server has a separately provisioned assignment for the same `sub` (`PlatformPrivilegePort.is_granted`).

Never infer platform privilege from:

- a missing `org_id`
- an email address
- Google (or any other) sign-in method
- the organization `admin` role

Invite and role APIs reject `platform:admin` and Super Administrator role names. Those APIs cannot grant or revoke platform authority.

A platform token must not carry an organization id. Organization admin tokens receive 403 on `/v1/platform/users`.

### Initial assignment

- **Production:** assign the Auth0 **Super Administrator** role and create the matching server-side assignment. Also set `app_metadata.elaiz.platform_granted` to true for that identity. Adding `platform:admin` to the USM API permission catalog is part of this contract. The post-login Action copies `platform:admin` onto a no-organization token when `platform_granted` is true or the tenant Super Administrator role is present. The API still requires the server-side assignment. See [Auth0 dashboard bootstrap](auth0-apps.md#super-administrator-bootstrap-usm-29).
- **Local (`AUTH_MODE=dev`):** seed subject `dev|platform` as a server-side grant and use `DEV_PLATFORM_TOKEN` only when the seeded organizations include `org_local`. Also seed `dev|admin` as an active admin membership of `org_local` so organization routes can enforce live membership. Omitting `org_local` skips both fixtures; tests mint a platform token and provision the grant through `PlatformPrivilegePort`. `AUTH_MODE=auth0` skips DevAuth seeding. Optional `AUTH0_PLATFORM_SUBJECT` grants that Auth0 `sub` in the in-memory platform store for local practice.

### Revocation

Remove the Auth0 Super Administrator role **and** the server-side assignment, then record an audit event. Subsequent platform calls return 403 even if an old token still lists `platform:admin`. Also set `app_metadata.elaiz.platform_granted` to false so later Action runs stop copying the permission.

USM-29 documents assignment and revocation. It does not add HTTP grant/revoke endpoints.

### Audit

Privileged reads and writes record `actor`, `target`, `scope` (`organization` or `platform`), `organization_id`, `action`, and `outcome`. Authenticated 403 denials on privileged user routes also record `outcome=denied`. Inspect `privileged_operation` lines on the API process log. Logs must not include tokens, secrets, emails, or request bodies. Missing or invalid authentication stays 401 and is not audited.

## Who does what

- **UserManagement** is the only product that invites users, assigns roles, and grants app access.
- **MultiProcessor2** enforces claims (hide admin-only actions; refuse APIs). It does not invite users.
- **Auth0** is the IdP. Passwords never live in our databases.

## How claims get on the token

The Auth0 post-login Action in [`docs/auth0-post-login-action.js`](auth0-post-login-action.js) copies context-specific roles, apps, and permissions, and copies the Organization id when the session is organization-scoped.

- claim URLs stay the same as USM-7
- `org_id` is optional
- `platform:admin` appears only for a no-organization session when `platform_granted` is true or the tenant Super Administrator role is present
- missing organization never implies platform access
- the API still requires `platform:admin` plus a separately provisioned server-side grant

Google sign-in does not replace that Action.

## Refresh and reauthorize

The Action recomputes claims from the current organization context and current `app_metadata` every time it runs, including refresh-token exchange.

- On an organization login that issues a refresh token (`offline_access`), the Action stores the organization id in **refresh-token metadata** (`elaiz_org_id`). It does **not** write the selected organization into `app_metadata`.
- Silent refresh (`getTokenSilently` or a refresh-token exchange) must keep the original context. It cannot switch from personal to an organization, or from organization A to organization B.
- To change context, start a new authorize (`loginWithRedirect`) with the chosen `organization` parameter, or with no organization for a personal or platform session.
- Do not persist "last organization" on the user profile. That would leak the previous context into a later personal login.

USM-19 and MUL consumers must reauthorize on context change. Reading a cached access token is not a context switch. The UserManagement SPA organization switcher starts a new Auth0 authorize with the chosen organization, or with no organization for a personal or platform session.

## In-memory migration and rollback

This ticket does not run a database migration. The in-memory adapter stores identities and memberships separately.

- **Forward:** one current `User` with required `organization_id` becomes one Identity plus one Membership (`InMemoryStore.import_legacy_users`).
- **Rollback:** allowed only while every identity still has exactly one membership. Restore `dict[UserId, User]` with required `organization_id` (`InMemoryStore.rollback_to_legacy_users`).
- **Rollback refuses** if any identity has zero memberships or more than one membership.
- **Unscoped lookup:** `UserDirectoryPort.get(user_id)` returns a projection only when the identity has zero or one memberships. Multiple memberships return no unique projection.
