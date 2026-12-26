# API changes for USM-29

USM-3 originally described `/v1/users...`. The live organization-scoped routes shipped with USM-17 / USM-18 are `/v1/admin/users`. This note records the USM-29 delta against those live routes.

## Organization-scoped operations (unchanged paths)

These routes stay limited to the authenticated principal's organization:

| Method | Path | Permission |
|--------|------|------------|
| `POST` | `/v1/admin/users` | `admin:users` |
| `GET` | `/v1/admin/users` | `admin:users` |
| `PATCH` | `/v1/admin/users/{user_id}/roles` | `admin:roles` |
| `PUT` (`PATCH` deprecated) | `/v1/admin/users/{user_id}/apps` | `admin:apps` |

USM-29 adds a live server check on every read and write:

- valid token, else 401
- non-empty token `org_id`, else 403
- organization exists and is active, else 403
- active membership for `(sub, org_id)` with `usm` and role `admin`, else 403
- membership-derived permission and token permission for the operation, else 403

Token claims are an upper bound. Other memberships are not unioned. Cross-organization updates remain 404 with no organization leak. `GET /v1/admin/ping` stays permission-free, but rejects a suspended membership or blocked account (USM-13).

Organization invite does not merge identities by email. If the email already exists, the API returns 409.

## Platform operations (new)

Super Administrator routes require `platform:admin` on the token **and** a server-side assignment. The token must not include an organization id.

| Method | Path | Scope |
|--------|------|--------|
| `GET` | `/v1/platform/users` | optional `organization_id`, or `independent=true` |
| `POST` | `/v1/platform/users` | body `organization_id` string or `null` |
| `PATCH` | `/v1/platform/users/{user_id}/roles` | body `organization_id` string or `null` |
| `PUT` (`PATCH` deprecated) | `/v1/platform/users/{user_id}/apps` | body `organization_id` string or `null` |

`organization_id: null` addresses personal access. Since USM-31 that includes the personal grants of an identity that also has memberships. Platform invite of an email that already exists returns 409. Shared members are seeded in tests by reusing the same identity id across organizations. Platform PATCH of an existing membership remains allowed. Attach and remove of extra memberships shipped in USM-31; see [API changes for USM-31](api-usm-31.md).

USM-16 made `PUT .../apps` the primary app-grant route on both routers; `PATCH .../apps` is a deprecated alias with the same handler. See [API changes for USM-16](api-usm-16.md).

Global directory pagination and search shipped in USM-31 as `GET /v1/platform/identities`; see [API changes for USM-31](api-usm-31.md). These platform operations exist so USM-29 can prove cross-organization and independent access.

## DevAuth seeding

When `AUTH_MODE=dev` and `org_local` is among the seeded organizations, the API seeds an active `dev|admin` membership of `org_local` and a server-side platform grant for `dev|platform`. Omitting `org_local` skips both fixtures. Callers must mint a platform token and provision the grant through `PlatformPrivilegePort`. `AUTH_MODE=auth0` skips DevAuth seeding. Optional `AUTH0_PLATFORM_SUBJECT` grants that Auth0 subject in memory for local practice.

## Audit

Privileged organization and platform user-route reads and writes emit `privileged_operation` lines on the API process log with `actor`, `target`, `scope`, `organization_id`, `action`, and `outcome`. Authenticated 403 denials, including viewer list and invite attempts, record `outcome=denied`. Audit lines omit tokens, emails, and request bodies. Missing or invalid authentication stays 401 and is not audited.

## Error shapes

401 / 403 / 404 / 409 keep `{ "error", "message" }`. Missing or invalid authentication stays 401. Insufficient authority stays 403. Attempts to assign `platform:admin` or Super Administrator through invite or role APIs return 403.
