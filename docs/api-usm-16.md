# API changes for USM-16

USM-16 adds `PUT` app-grant assignment that grants or revokes UserManagement (`usm`) and MultiProcessor (`mul`) access in one explicit scope. The ticket sketches `PUT /v1/users/{id}/apps`. That path is not live. Like USM-15, the route ships on the existing routers split by USM-29:

| Method | Path | Caller | Scope |
|--------|------|--------|-------|
| `PUT` | `/v1/admin/users/{user_id}/apps` | Organization admin (`admin:apps`) | Always the token `org_id` |
| `PUT` | `/v1/platform/users/{user_id}/apps` | Super Administrator (`platform:admin` plus server grant) | Body `organization_id`: string for a membership, `null` for an independent personal account |

`PATCH` on both paths stays as a **deprecated** alias. It shares the same handler, so it applies the same validation, including the new organization scope check and the active-member check.

Both routes return the user shape `{ id, email, organization_id, roles, apps, status }`, with `organization_id` set to the selected scope.

## Replace semantics

The body `apps` list replaces the apps of the selected membership or personal access. An empty list is valid and clears that scope only; the membership itself, its roles, and its status stay in place. Other memberships and personal access are unchanged. Duplicates are removed while keeping order (`["mul", "mul"]` becomes `["mul"]`).

Only `usm` and `mul` are accepted. Any other value, such as `desktop`, `website`, or `MUL`, returns 422. See [Auth0 claims: App identifiers](auth0-claims.md#app-identifiers) for the registration rule before adding a new id.

## Scope selection

- **Organization route.** The scope is always the token `org_id`. The body may include `organization_id`. If the key is present and differs from the token `org_id`, including an explicit `null`, the route returns 403 and records an audited denial. No organization admin can change personal grants or another organization's grants.
- **Platform route.** `organization_id` is a required key. A missing key returns 422, so the scope is always explicit. A string selects that organization membership; `null` selects the personal grants of the identity. Since USM-31 this works for identities that also have memberships, and changes only the personal grants; see [API changes for USM-31](api-usm-31.md#personal-grants-for-identities-with-memberships).

## Who may do what

- **Organization admins** may change apps only for their own organization's members whose membership is `active` or `invited`, and only within the organization's `allowed_apps`. Suspended members and blocked accounts (both project as `disabled`) return 403. They cannot remove `usm` from a current administrator (USM-32), and they cannot touch personal grants or other organizations.
- **Platform admins** may change personal grants and organization grants, including for inactive organizations and suspended members. Organization grants must still fit the organization's `allowed_apps`. Personal grants are outside that limit (USM-32).

## App grants never confer administrator authority

The apps route never writes roles. Delegated admin routes require role `admin` on the caller's live membership, and `admin:*` permissions are derived only from that role. Granting `usm` or `mul` to a viewer or editor does not let them call admin APIs, even with a token that claims `admin`.

## Validation order

1. Missing or invalid bearer token: 401.
2. Organization or platform guard fails (missing `admin:apps`, no active admin membership with `usm`, missing platform grant, or an organization token on the platform route): 403.
3. Invalid body: 422. This covers an unknown app id, a missing `apps` key, or a missing platform `organization_id` key.
4. Organization route body `organization_id` does not match the token `org_id`: 403.
5. No membership in the selected scope: 404. Organization callers get 404 for members of another organization with no organization leak.
6. Organization route target membership suspended or account blocked: 403.
7. Organization admin removes `usm` from an administrator: 403 (USM-32).
8. Requested apps exceed the organization's `allowed_apps` (organization scope, both routes): 403.

| Status | When |
|--------|------|
| 200 | Apps replaced |
| 401 | Missing or invalid authentication |
| 403 | Insufficient authority, unauthorized scope, inactive target, USM removal from an administrator, or apps beyond `allowed_apps` |
| 404 | Unknown user or no membership in the selected scope |
| 422 | Unknown app id, missing `apps`, or missing platform `organization_id` key |

All errors keep `{ "error", "message" }`.

## Production storage (Auth0)

Live Auth0 Management API wiring remains USM-12+. When it lands, app writes must go through `replace_scoped_apps` in `adapters/auth0/app_metadata.py`. It updates only `app_metadata.elaiz.organizations[org_id].apps`, or `app_metadata.elaiz.personal.apps` when the scope is `null`, and preserves `roles`, `status`, `platform_granted`, and every other key. It never writes flat `app_metadata.roles` or `app_metadata.apps`. A missing scope entry raises `KeyError`, which maps to 404. See [Auth0 claims: Scoped assignment storage](auth0-claims.md#scoped-assignment-storage).

## Audit

`PUT` reuses the `assign_apps` action with outcomes `allowed`, `denied`, and `not_found`. Tokens, emails, and request bodies stay out of the log. Missing authentication stays 401 and is not audited.

## Out of scope

The website MultiProcessor toggle is USM-23; the SPA is unchanged. MUL gateway enforcement of the `mul` grant belongs to the MultiProcessor2 repo.
