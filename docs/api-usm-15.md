# API changes for USM-15

USM-15 adds `PUT` role assignment that replaces viewer, editor, or admin roles in one explicit scope. The ticket sketches `PUT /v1/users/{id}/roles`. That path is not live. USM-29 split organization and platform authority, so the route ships on the existing routers:

| Method | Path | Caller | Scope |
|--------|------|--------|-------|
| `PUT` | `/v1/admin/users/{user_id}/roles` | Organization admin (`admin:roles`) | Always the token `org_id` |
| `PUT` | `/v1/platform/users/{user_id}/roles` | Super Administrator (`platform:admin` plus server grant) | Body `organization_id`: string for a membership, `null` for personal access |

`PATCH` on both paths stays as a **deprecated** alias. It shares the same handler, so it applies the same validation, including the new empty-list 422 and the organization scope check.

Both routes return the user shape `{ id, email, organization_id, roles, apps, status }`, with `organization_id` set to the selected scope.

## Replace semantics

The body `roles` list replaces the roles of the selected membership or personal access. Other memberships, personal access, app grants, and status are unchanged. Duplicates are removed while keeping order.

## Scope selection

- **Organization route.** The scope is always the token `org_id`. The body may include `organization_id`. If the key is present and differs from the token `org_id`, including an explicit `null`, the route returns 403 and records an audited denial. No organization admin can modify personal roles or another organization's membership.
- **Platform route.** `organization_id` is a required key. A missing key returns 422, so the scope is always explicit. Platform callers may target any organization, including inactive ones, or personal access with `null`. Since USM-31, `null` addresses the personal grants of any identity, including one that also has memberships; see [API changes for USM-31](api-usm-31.md#personal-grants-for-identities-with-memberships).

## Validation order

1. Missing or invalid bearer token: 401.
2. Organization or platform guard fails (missing `admin:roles`, no active admin membership, missing platform grant): 403.
3. Organization route body `organization_id` does not match the token `org_id`: 403.
4. Empty `roles` list: 422.
5. A platform privilege name such as `platform:admin` or `Super Administrator`: 403. Platform authority is never granted through this endpoint (USM-29).
6. Any other value outside `viewer`, `editor`, `admin` (for example `superuser`, `owner`, `superadmin`): 422.
7. No membership in the selected scope: 404. Organization callers get 404 for members of another organization with no organization leak.
8. Organization admin adds or removes `admin`: 403 (USM-32). Only platform callers can confer or revoke delegated admin authority.

| Status | When |
|--------|------|
| 200 | Roles replaced |
| 401 | Missing or invalid authentication |
| 403 | Insufficient authority, unauthorized scope, platform privilege name, or delegation limit |
| 404 | Unknown user or no membership in the selected scope |
| 422 | Empty list, unknown role, or missing platform `organization_id` key |

All errors keep `{ "error", "message" }`.

## Production storage (Auth0)

Live Auth0 Management API wiring remains USM-12+. When it lands, role writes must go through `replace_scoped_roles` in `adapters/auth0/app_metadata.py`. It updates only `app_metadata.elaiz.organizations[org_id].roles`, or `app_metadata.elaiz.personal.roles` when the scope is `null`, and preserves every other key. It never writes flat `app_metadata.roles` or `app_metadata.apps`. A missing scope entry raises `KeyError`, which maps to 404. See [Auth0 claims: Scoped assignment storage](auth0-claims.md#scoped-assignment-storage).

## Audit

`PUT` reuses the `assign_roles` action with outcomes `allowed`, `denied`, `not_found`, and `conflict`. Tokens, emails, and request bodies stay out of the log. Missing authentication stays 401 and is not audited.

## Out of scope

Custom roles are not supported; the role set stays `viewer`, `editor`, `admin`. The website role dropdown shipped in USM-22; see [USM-22 verification](web-usm-22-verification.md).
