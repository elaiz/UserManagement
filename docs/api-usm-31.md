# API changes for USM-31

USM-31 gives Super Administrators a global identity directory and lets them manage independent users and memberships without an organization context. The new routes live under `/v1/platform/identities`. `/v1/platform/users` keeps its per-membership projection shape for the SPA and the USM-29, USM-13, USM-15, and USM-16 contracts.

Every route uses the USM-29 platform guard: `platform:admin` on a token **without** `org_id`, a server-side grant, and a caller account that is not disabled. Organization-admin tokens, platform tokens that carry `org_id`, viewers, and grant-less callers get 403, and the denial is audited. Missing or invalid tokens get 401.

Production Auth0 Management API wiring remains USM-12+. The live process still uses in-memory ports. The SPA is unchanged.

## Routes

| Method | Path | Permission | Audit action | Success |
|--------|------|------------|--------------|---------|
| `GET` | `/v1/platform/identities` | `admin:users` | `list_directory` | 200 page |
| `GET` | `/v1/platform/identities/{user_id}` | `admin:users` | `get_identity` | 200 item |
| `POST` | `/v1/platform/identities` | `admin:users` | `onboard_identity` | 201 item |
| `POST` | `/v1/platform/identities/{user_id}/memberships` | `admin:users` | `attach_membership` | 201 item |
| `DELETE` | `/v1/platform/identities/{user_id}/memberships/{organization_id}` | `admin:users` | `remove_membership` | 204 |

## Directory search

`GET /v1/platform/identities?scope=...&organization_id=...&q=...&offset=0&limit=50`

| Query | Rule |
|-------|------|
| `scope` | Required: `all`, `independent`, or `organization`. A missing or unknown scope returns 422, so a missing organization never means global access. |
| `organization_id` | Required when `scope=organization`. Must be omitted for `all` and `independent` (422). An unknown organization returns 404. Inactive organizations are listed. |
| `q` | Optional. Trimmed, case-insensitive substring match on email and id. Maximum 254 characters. |
| `offset` | `>= 0`, default `0`. |
| `limit` | `1` to `200`, default `50`. |

- `all` lists every identity.
- `independent` lists identities with no membership.
- `organization` lists identities with a membership in `organization_id`, whatever that membership's status.

Results are sorted by email (case-insensitive), then id. Each item is one identity, never one membership. An identity in two organizations appears once, and `total` counts unique identities before paging.

```json
{
  "items": [
    {
      "id": "dev|shared",
      "email": "shared@example.com",
      "account_status": "active",
      "independent": false,
      "personal": {"status": "invited", "roles": [], "apps": ["usm"]},
      "memberships": [
        {
          "organization_id": "org_a",
          "organization_name": "Org A",
          "organization_active": true,
          "status": "active",
          "roles": ["admin"],
          "apps": ["usm"],
          "effective_apps": ["usm"]
        }
      ]
    }
  ],
  "total": 1,
  "offset": 0,
  "limit": 50
}
```

`account_status`, `personal.status`, and each membership `status` are raw values and are never overlaid. A blocked account shows `account_status: "disabled"` while each membership keeps its own status. This differs from `/v1/platform/users`, which projects an account block onto every row. `effective_apps` is the membership grant intersected with the organization `allowed_apps`. Memberships are sorted by `organization_id`.

`GET /v1/platform/identities/{user_id}` returns one item, or 404 for an unknown identity.

## Onboard an independent identity

`POST /v1/platform/identities`

```json
{"email": "person@example.com", "subject": "google-oauth2|123", "roles": ["viewer"], "apps": ["usm"]}
```

- The identity is created with no membership. `roles` and `apps` become personal grants, which are outside any organization `allowed_apps`.
- The body has no organization field. Unknown fields, including `organization_id`, return 422. Use the attach route to add memberships.
- `subject` is optional. Use it to pin the Auth0 user id, for example `google-oauth2|123` for a person who signs in with Google, so a later Google login resolves to this identity. Without it the API mints a new id. A blank subject or one with control characters returns 422.
- An existing email (case-insensitive) or an existing subject returns 409. Identities are never linked or merged by email.
- Platform privilege names such as `platform:admin` in `roles` return 403. Unknown roles or apps return 422.
- Personal status starts `invited`; account status starts `active`.

## Attach a membership

`POST /v1/platform/identities/{user_id}/memberships`

```json
{"organization_id": "org_a", "roles": ["viewer"], "apps": ["usm"], "status": "invited"}
```

- The identity is targeted by `user_id`. There is no email field (unknown fields return 422), so attach never links by email.
- `status` is `invited` (default) or `active`. Any other value returns 422.
- Personal grants, account status, and other memberships are unchanged, so an independent user keeps personal access after joining an organization.
- An unknown identity or organization returns 404. An existing membership in that organization returns 409. Apps beyond the organization `allowed_apps` return 403.
- Inactive organizations are allowed for platform callers, matching USM-15 and USM-16.

## Remove a membership

`DELETE /v1/platform/identities/{user_id}/memberships/{organization_id}` returns 204 with an empty body.

- Only that membership is deleted. Personal grants, account status, and other memberships are unchanged.
- Removing the last membership leaves an independent identity. It keeps only its personal grants; former organization roles, including `admin`, are not inherited. Old tokens for that organization get 403 on organization admin routes.
- Any saved pre-suspend status for that membership is dropped, so a later attach starts fresh.
- An unknown identity or membership returns 404.
- Removing the last active administrator of an organization is allowed. Recover with platform designation (USM-32).

## Personal grants for identities with memberships

`PUT` (and deprecated `PATCH`) on `/v1/platform/users/{user_id}/roles` and `/v1/platform/users/{user_id}/apps` with `organization_id: null` now address the personal grants of **any** identity, including one that also has memberships. Before USM-31 this returned 404 for identities with memberships. Only the personal grants change; every membership is untouched. Unknown identities still return 404.

Organization routes are unchanged. Their scope is always the token `org_id`, and a body `organization_id` of `null` still returns 403, so organization admins cannot touch personal grants. `POST /v1/admin/users` still requires `organization_id` (422 when missing).

## Account versus membership disable

USM-13 routes are unchanged:

- `POST /v1/platform/users/{user_id}/disable` with `scope: "account"` blocks the identity everywhere without rewriting memberships.
- `scope: "membership"` with `organization_id` suspends only that membership.
- Account enable does not restore memberships that were suspended before the block.

The directory reports these separately: `account_status` for the block, and each membership `status` for suspensions.

## Audit

Every handler emits the `privileged_operation` line with `actor`, `target`, `scope`, `organization_id`, `action`, `outcome`, and a new `target_scope`:

| `target_scope` | Used for |
|----------------|----------|
| `directory` | `list_directory`, `get_identity`, and platform `list_users` |
| `personal` | `onboard_identity`, platform invite with `organization_id: null`, and platform role or app changes with `organization_id: null` |
| `membership` | `attach_membership`, `remove_membership`, membership suspend and restore, and platform invite, role, or app changes in an organization |
| `account` | `disable_account` and `enable_account` |

`target_scope` separates personal-grant changes from account-wide changes, which both have `organization_id: null`. Outcomes are `allowed`, `denied`, `not_found`, and `conflict`. Guard denials are recorded by the platform guard with the route's audit action and, when the route's target is known before the body is read, the same `target_scope`. Tokens, emails, and request bodies stay out of the log. Missing authentication stays 401 and is not audited.

## Errors

All errors keep `{ "error", "message" }`.

| Status | When |
|--------|------|
| 401 | Missing or invalid bearer token |
| 403 | Not a platform caller, token carries `org_id`, disabled caller account, platform privilege name in roles, or apps beyond `allowed_apps` on attach |
| 404 | Unknown identity, organization, or membership |
| 409 | Onboard with an existing email or subject; attach to an organization the identity already belongs to |
| 422 | Missing or invalid `scope`, `organization_id` with the wrong scope, `q`/`offset`/`limit` out of range, unknown role or app, invalid attach `status`, blank `subject`, or an unexpected body field |

## Production storage (Auth0)

When the Management API adapter lands:

- Attach adds `app_metadata.elaiz.organizations[organization_id]` and adds the user to the Auth0 Organization.
- Remove deletes that entry and removes the Auth0 Organization member.
- Neither touches `app_metadata.elaiz.personal` or the account `blocked` flag.
- Onboarding with `subject` targets that exact Auth0 user id.
- Nothing searches, links, or merges accounts by email; verified-email account linking is out of scope.

See [Auth0 claims](auth0-claims.md).
