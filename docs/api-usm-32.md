# API changes for USM-32

USM-32 adds platform organization lifecycle, administrator delegation, and membership-scoped suspend/restore. Organization-admin user routes stay on `/v1/admin/users`. Super Administrator routes keep the USM-29 dual check: `platform:admin` on a token **without** `org_id`, plus a server-side grant.

Production Auth0 Management API wiring remains USM-12+. The live process still uses in-memory ports. Auth0 stub signatures now match the expanded `OrganizationPort` and membership suspend methods so later adapters compile. The SPA never calls the Management API.

## Organization catalog

An organization record has `id`, display `name`, optional Auth0-style `slug`, `active`, and `allowed_apps`.

- Display names are trimmed, 1–100 characters, and reject control characters. Invalid names return 422.
- Names are unique case-insensitively across active and inactive organizations. Conflicts return 409.
- In-memory ids use `org_` plus a UUID hex string. Production ids will be Auth0 organization ids.
- There is no hard delete. Deactivate is the removal path. Memberships stay in place.
- Seeded organizations such as `org_local` allow `usm` and `mul` so existing admin fixtures keep MUL grants. Newly created organizations allow `usm` only unless the platform sets otherwise.

## Platform organization routes

All of these require a platform Super Administrator session.

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/v1/platform/organizations` | List active and inactive organizations |
| `POST` | `/v1/platform/organizations` | Create; body `name`, optional `allowed_apps` |
| `GET` | `/v1/platform/organizations/{organization_id}` | Retrieve, including inactive |
| `PATCH` | `/v1/platform/organizations/{organization_id}` | Rename; body `name` |
| `POST` | `/v1/platform/organizations/{organization_id}/deactivate` | Deactivate; idempotent 200 |
| `POST` | `/v1/platform/organizations/{organization_id}/reactivate` | Reactivate; idempotent 200 |
| `PATCH` | `/v1/platform/organizations/{organization_id}/allowed-apps` | Set the delegable app ceiling |
| `GET` | `/v1/platform/organizations/{organization_id}/administrators` | List members with role `admin` |
| `POST` | `/v1/platform/organizations/{organization_id}/administrators` | Designate; body `user_id` of an existing member |
| `DELETE` | `/v1/platform/organizations/{organization_id}/administrators/{user_id}` | Revoke `admin`, keep the membership |

Unknown organizations return 404. Organization admins receive 403 on these routes.

Designation adds role `admin` and ensures `usm` is granted, without exceeding `allowed_apps`. The identity must already hold a membership in that organization. A known identity with no membership returns 409 and points to the USM-31 attach route, `POST /v1/platform/identities/{user_id}/memberships` ([API changes for USM-31](api-usm-31.md)). Invited administrators remain inactive until they accept; they cannot use delegated admin routes until the membership is active.

Revocation strips `admin` and preserves viewer or editor roles. Platform callers may revoke the last active administrator. Organization callers cannot.

Platform user routes may still operate on inactive organizations. Organization sessions cannot.

## Delegated organization administration

Organization admins may invite, list, suspend, restore, and assign viewer or editor plus apps inside `allowed_apps`. They cannot:

- create, rename, deactivate, or list organizations
- promote a member to `admin` or invite with role `admin`
- demote an administrator or strip role `admin` via `PATCH /v1/admin/users/{user_id}/roles` (403). Only `DELETE /v1/platform/organizations/{organization_id}/administrators/{user_id}` can revoke administrator authority
- remove `usm` from a current administrator via `PUT /v1/admin/users/{user_id}/apps` or its deprecated `PATCH` alias (403; see [API changes for USM-16](api-usm-16.md)). That would disable the administrator, including the last usable admin, without the platform revocation flow
- grant apps outside the organization catalog
- grant `platform:admin` (already rejected by USM-29)

The app ceiling also applies to platform assignments into an organization. Personal or independent grants are outside the ceiling. Reducing `allowed_apps` does not immediately strip stored member grants. The next assignment must fit the new ceiling. Live organization authorization intersects membership apps with `allowed_apps`, so removing `usm` denies subsequent organization admin calls.

## Membership suspend and restore

Suspend is membership-scoped. It sets that membership to `disabled` and leaves the identity account, personal access, and other memberships unchanged. These PATCH routes still do not call identity-wide `set_blocked`. USM-13 exposes account blocking on `POST /v1/platform/users/{user_id}/disable` with `scope=account`. See [API changes for USM-13](api-usm-13.md).

| Method | Path | Body |
|--------|------|------|
| `PATCH` | `/v1/admin/users/{user_id}/status` | `{ "status": "disabled" }` suspends; `{ "status": "active" }` or `"invited"` restores |
| `PATCH` | `/v1/platform/users/{user_id}/status` | same, plus required `organization_id` |

Restore returns the membership to the status it had before suspend (`invited` or `active`). Organization admins cannot suspend the last active administrator (409). Platform callers can.

Deactivating an organization makes subsequent organization-scoped operations return 403. Other memberships and personal sessions keep working. Reactivation restores the previous organization access without rewriting memberships.

## Recovery when an organization has no active administrator

An organization with zero active administrators cannot self-recover. A Super Administrator:

1. Signs in without an organization so the token carries `platform:admin`.
2. Lists organizations with `GET /v1/platform/organizations` and opens the target, including if it is inactive.
3. Lists members with `GET /v1/platform/users?organization_id=...`, or invites a new email with `POST /v1/platform/users`. An existing email still returns 409 on invite; attach that identity by `user_id` with `POST /v1/platform/identities/{user_id}/memberships` (USM-31).
4. Designates that existing member with `POST /v1/platform/organizations/{organization_id}/administrators`.
5. Reactivates the organization if it was deactivated.

The designated person must accept an invitation before the membership becomes active and can administer the organization.

## Audit

New lifecycle and delegation operations emit the existing `privileged_operation` log line with `actor`, `target`, `scope`, `organization_id`, `action`, and `outcome`. Actions include `list_organizations`, `create_organization`, `rename_organization`, `deactivate_organization`, `reactivate_organization`, `set_allowed_apps`, `list_organization_admins`, `designate_organization_admin`, `revoke_organization_admin`, `suspend_membership`, and `restore_membership`. Authenticated 403 denials are recorded. Tokens, emails, and request bodies stay out of the log. Missing authentication stays 401 and is not audited.

## Error shapes

401 / 403 / 404 / 409 / 422 keep `{ "error", "message" }`. Duplicate organization names are 409. Invalid names are 422. Last-admin suspend by an organization administrator is 409. Organization administrators cannot demote an administrator via role assignment (403).
