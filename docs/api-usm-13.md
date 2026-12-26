# API changes for USM-13

USM-13 adds explicit disable and enable routes for one membership or a whole account. Organization-admin user routes stay on `/v1/admin/users`. Super Administrator routes keep the USM-29 dual check: `platform:admin` on a token **without** `org_id`, plus a server-side grant.

The original contract sketches `/v1/users/{user_id}/disable`. Those paths are not live. USM-29 already split organization and platform authority, so disable and enable ship on `/v1/admin` and `/v1/platform`. A missing `organization_id` never defaults to account-wide blocking.

USM-32 `PATCH .../status` remains for membership suspend and restore. The new POST routes share the same membership use cases and return **204 No Content**.

Production Auth0 Management API wiring remains USM-12+. The live process still uses in-memory ports. A future Auth0 adapter would map `set_blocked` to Management API `Users.update` with `blocked=true`. The SPA is unchanged.

## Disable and enable routes

Every disable or enable body requires an explicit `scope`:

| `scope` | `organization_id` | Effect |
|---------|-------------------|--------|
| `"membership"` | required | Suspend or restore that membership only |
| `"account"` | must be omitted | Block or unblock the identity account |

Missing or unknown `scope`, `membership` without `organization_id`, or `account` with `organization_id` return 422.

| Method | Path | Caller | Allowed scope |
|--------|------|--------|----------------|
| `POST` | `/v1/admin/users/{user_id}/disable` | Organization admin | `membership` in the caller's organization |
| `POST` | `/v1/admin/users/{user_id}/enable` | Organization admin | `membership` in the caller's organization |
| `POST` | `/v1/platform/users/{user_id}/disable` | Super Administrator | `membership` or `account` |
| `POST` | `/v1/platform/users/{user_id}/enable` | Super Administrator | `membership` or `account` |

Organization administrators cannot use `scope=account` (403). Organization calls with a different `organization_id` return 403. Organization administrators receive 404 for independent users and for members of another organization.

Platform membership disable may suspend the last active administrator. Organization disable of the last active administrator returns 409, matching USM-32.

Unknown identities or memberships in an authorized scope return 404. Viewer tokens return 403. Missing tokens return 401. Denied actions make no change.

## Membership disable

Membership disable calls `suspend_membership`. It sets that membership to `disabled` and leaves `identity.account_status`, personal access, and other memberships unchanged. `set_blocked` is not called.

A person in two organizations can be disabled in one organization and remain active in the other. `GET /v1/admin/ping` with a token for the suspended organization returns 403. A token for the unaffected organization still returns 200. List endpoints include disabled users.

Restore returns the membership to the status it had before suspend (`invited` or `active`). Enable is idempotent: restoring a membership that is not disabled leaves the current status.

Organization administrators may locally disable a user whose account is already blocked. That suspends the membership and still returns 204.

## Account disable

Account disable is platform-only. It calls `set_blocked` and sets `identity.account_status` to `DISABLED`. Every projection of that identity, including independent accounts and every membership, reports `disabled`. Individual membership rows are not rewritten.

Platform routes also reject a caller whose directory identity is `DISABLED`, even when the token still carries `platform:admin` and the server-side grant remains. A grant-only platform subject with no directory identity is unchanged. Re-enabling the account restores platform access on the next request. Repeated account disable is idempotent and keeps the saved pre-block status.

Independent invited users keep `account_status` `ACTIVE` and `personal_status` `INVITED` until blocked. Unblocking restores the saved `account_status`, so the independent projection returns to `invited` or `active` as appropriate.

`POST .../enable` with `scope=account` unblocks the account. Previously suspended memberships stay `disabled`.

Organization enable cannot undo a platform block. It restores the local membership and returns 204. The identity stays blocked, so `GET` continues to show `disabled`.

## Identity routes

`GET /v1/admin/ping` and `GET /v1/admin/session` still skip permission checks, but they honor directory suspension:

1. A subject with no directory identity (for example `dev|viewer` or a grant-only `dev|platform`) gets 200.
2. If the identity's account is blocked, every token for that subject gets 403 `Account is disabled`, including personal tokens without `org_id`.
3. If the token has an `org_id` and that membership is `disabled`, the token gets 403 `Membership is suspended`.
4. Otherwise the route returns 200. An `invited` membership, a token for an organization with no membership record, and a deactivated organization (USM-32) are not denied here.

A local membership suspend leaves personal access (a token without `org_id`) and other organizations at 200. An account block revokes all of them. After the account is unblocked, tokens for memberships that were suspended before the block stay 403 until those memberships are enabled. Enable restores 200 on the next request. These denials are not audited.

## Audit

Disable and enable emit the existing `privileged_operation` log line with `actor`, `target`, `scope`, `organization_id`, `action`, and `outcome`. Actions are `suspend_membership`, `restore_membership`, `disable_account`, and `enable_account`. Guard denials use `disable_user` or `enable_user`. Authenticated 403 denials from those disable and enable guards are recorded. Tokens, emails, and request bodies stay out of the log. Missing authentication stays 401 and is not audited. Identity-route 403 denials from `GET /v1/admin/ping` and `GET /v1/admin/session` are not audited.

## Error shapes

401 / 403 / 404 / 409 / 422 keep `{ "error", "message" }`. Successful disable and enable return 204 with an empty body.
