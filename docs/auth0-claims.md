# Auth0 claim, role, and app-id schema

This document is the locked contract for Auth0 token claims used by UserManagement (USM) and MultiProcessor2 (MUL). Both products must interpret a signed-in person the same way. **Do not invent different claim URLs, role names, or app ids.**

Copy or link this file from MultiProcessor2 when that repo exists, so MUL and USM stay on one schema.

No Auth0 dashboard changes belong in the ticket that first published this file (USM-7). Implementing the post-login Action is USM-10. USM-29 extends the contract for optional organization context, multi-membership identities, and a separately provisioned platform privilege. USM-30 changes USM hosted login policy and Google sign-in; it does not change these claim URLs. Google sign-in still never grants platform privilege.

## Token claims

Custom namespace: `https://elaiz.app/`

| Claim | Type | Example | Meaning |
|-------|------|---------|---------|
| `https://elaiz.app/roles` | string[] | `["admin"]` | viewer, editor, or admin for the **active** organization membership |
| `https://elaiz.app/permissions` | string[] | `["admin:users","host:apps"]` | Fine-grained permissions for the active context |
| `https://elaiz.app/apps` | string[] | `["usm","mul"]` | Products this person may open in the active context |
| `https://elaiz.app/org_id` | string (optional) | `org_test` | Auth0 Organization id for the active membership. Omit or leave empty for a personal session or a platform Super Administrator session |
| `aud` (USM API) | string | `https://api.usm.elaiz.local` | Audience user-admin-service validates |
| `aud` (MUL API) | string | `https://api.mul.elaiz.local` | Audience MUL gateway will validate later |

`org_id` is no longer required on every token. A missing organization never grants platform authority.

## App identifiers

| Id | Product | Client type |
|----|---------|-------------|
| `usm` | UserManagement admin website | Auth0 SPA |
| `mul` | MultiProcessor2 Windows desktop host | Auth0 Native |

Future products add a new short id in this table. Do not reuse `usm` or `mul`.

## Roles and permissions

| Role | Permissions granted |
|------|---------------------|
| `viewer` | none of `admin:*` (may still have `host:apps` if `mul` is granted) |
| `editor` | `media:submit`; `host:apps` if `mul` granted |
| `admin` | `admin:users`, `admin:roles`, `admin:apps`, plus editor permissions |

`https://elaiz.app/apps` is independent of role: an admin might have no `mul`; a viewer might have `mul`.

Organization roles stay `viewer`, `editor`, and `admin`. **`platform:admin` is not a role.** It is a permission on `https://elaiz.app/permissions`.

## Identities, memberships, and personal accounts

One identity (`sub`) may have:

- zero memberships — independent / personal account
- one membership
- multiple memberships, each with its own status, roles, and application grants

Effective organization permissions come only from the **verified active membership** named by the token `org_id`. Rights from other memberships are never unioned. No active organization means no organization authority. An ordinary personal identity cannot administer users.

The server also denies inactive memberships and inactive organizations, even when the token still carries admin claims.

Existing single-organization records remain valid: each current user row maps to one identity plus one membership with the same id, email, organization, roles, apps, and status.

Invite APIs do not attach a second membership by matching an unverified email. An existing email returns 409. Multi-membership attach and remove remain USM-31 and require explicit identity targeting.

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

- **Production:** assign the Auth0 **Super Administrator** role and create the matching server-side assignment. Adding `platform:admin` to the USM API permission catalog is part of this contract. The post-login Action that copies the permission onto the token remains **USM-10**. See [Auth0 dashboard bootstrap](auth0-apps.md#super-administrator-bootstrap-usm-29).
- **Local (`AUTH_MODE=dev`):** seed subject `dev|platform` as a server-side grant and use `DEV_PLATFORM_TOKEN` only when the seeded organizations include `org_local`. Also seed `dev|admin` as an active admin membership of `org_local` so organization routes can enforce live membership. Omitting `org_local` skips both fixtures; tests mint a platform token and provision the grant through `PlatformPrivilegePort`. `AUTH_MODE=auth0` skips seeding.

### Revocation

Remove the Auth0 Super Administrator role **and** the server-side assignment, then record an audit event. Subsequent platform calls return 403 even if an old token still lists `platform:admin`.

USM-29 documents assignment and revocation. It does not add HTTP grant/revoke endpoints.

### Audit

Privileged reads and writes record `actor`, `target`, `scope` (`organization` or `platform`), `organization_id`, `action`, and `outcome`. Authenticated 403 denials on privileged user routes also record `outcome=denied`. Inspect `privileged_operation` lines on the API process log. Logs must not include tokens, secrets, emails, or request bodies. Missing or invalid authentication stays 401 and is not audited.

## Who does what

- **UserManagement** is the only product that invites users, assigns roles, and grants app access.
- **MultiProcessor2** enforces claims (hide admin-only actions; refuse APIs). It does not invite users.
- **Auth0** is the IdP. Passwords never live in our databases.

## How claims get on the token

An Auth0 post-login Action copies context-specific roles, apps, and permissions, and copies the Organization id when the session is organization-scoped. Implementing that Action is **USM-10**. USM-30 Google sign-in does not replace that Action. Coordinate with USM-10 so that:

- claim URLs stay the same as USM-7
- `org_id` is optional
- `platform:admin` appears only for a provisioned Super Administrator session
- missing organization never implies platform access

This document only describes the contract.

## In-memory migration and rollback

This ticket does not run a database migration. The in-memory adapter stores identities and memberships separately.

- **Forward:** one current `User` with required `organization_id` becomes one Identity plus one Membership (`InMemoryStore.import_legacy_users`).
- **Rollback:** allowed only while every identity still has exactly one membership. Restore `dict[UserId, User]` with required `organization_id` (`InMemoryStore.rollback_to_legacy_users`).
- **Rollback refuses** if any identity has zero memberships or more than one membership.
- **Unscoped lookup:** `UserDirectoryPort.get(user_id)` returns a projection only when the identity has zero or one memberships. Multiple memberships return no unique projection.
