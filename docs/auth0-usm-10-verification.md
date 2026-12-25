# USM-10 context-claim verification

These checks are manual. They are separate from `uv run pytest` and any later
CI. Pytest does not prove Auth0 token claims.

The post-login Action source is
[docs/auth0-post-login-action.js](auth0-post-login-action.js). The claim
contract is [docs/auth0-claims.md](auth0-claims.md). Dashboard deploy steps are
in [docs/auth0-apps.md](auth0-apps.md#organizations-fixtures-and-the-post-login-action-usm-10).

Decode tokens locally, record only claim names and non-secret values, then
discard the tokens. Do not record emails, passwords, live JWTs, refresh tokens,
client secrets, or screenshots that show secrets. Generated organization ids
may be noted as present or absent; do not paste tokens next to them.

`AUTH_MODE=auth0` validates Auth0 RS256 access tokens (USM-19). A correct Auth0
access token can pass `GET /v1/admin/ping`. Admin user routes still require live
membership or a platform grant.

## Repeatable steps

1. Confirm Organizations are enabled.
2. Confirm `elaiz-dev` (Elaiz Dev) and `elaiz-dev-b` (Elaiz Dev B) exist and
   that **Cubicle Ninja** was left unchanged.
3. Confirm Membership On Authentication is off on the participating
   organizations.
4. Confirm each fixture user has scoped `app_metadata.elaiz` and that the
   Action on the Login flow matches the git source.
5. Sign in to **Cubicle Ninja User Management** with audience
   `https://api.usm.elaiz.local`. Use an explicit `organization` parameter, or
   no organization, for the persona under test.
6. Decode the access token locally. Check the four namespaced claims. Discard
   the token.

Personas:

1. **elaiz-dev admin.** Access token includes `https://elaiz.app/roles`
   containing `admin`, `https://elaiz.app/permissions` containing
   `admin:users`, `admin:roles`, and `admin:apps` (plus `host:apps` and
   `media:submit` because `mul` is granted), `https://elaiz.app/apps`
   containing `usm` and `mul`, and `https://elaiz.app/org_id` equal to the
   elaiz-dev Auth0 organization id. No `platform:admin`. This person is not a
   Super Administrator.
2. **Second organization.** The same or another member signs in to
   `elaiz-dev-b`. Expect `https://elaiz.app/roles` containing `editor`,
   that organization's apps and derived permissions (`media:submit`, plus
   `host:apps` if `mul` is granted), and `https://elaiz.app/org_id` equal
   to the elaiz-dev-b Auth0 organization id. Elaiz Dev `admin` rights,
   `admin:users`, `admin:roles`, and `admin:apps` are absent.
3. **Independent account.** Sign-in completes with **no** `org_id`, no
   fabricated organization, no admin grants, and no `platform:admin`.
4. **Platform Super Administrator.** A no-organization login includes
   `platform:admin` and omits `org_id` when `platform_granted` is true or
   the tenant Super Administrator role is present. An organization admin
   token does not include `platform:admin`. If that Super Administrator
   later chooses an organization, `platform:admin` is suppressed. The API
   still requires a server-side grant in addition to the token claim.
5. **Missing assignment.** Organization login with no
   `elaiz.organizations[orgId]` yields empty grants and that `org_id`.
6. **Inactive membership.** `status` of `invited` or `disabled` yields empty
   grants.
7. **Mismatched membership.** An assignment exists for organization A, but the
   session is organization B. The organization B token does not carry
   organization A grants.
8. **Context switch.** After an elaiz-dev admin login, reauthorize into the
   second organization or a personal session. The new token must not leak the
   previous admin grants. Silent refresh of the first session must not pick up
   the second context.
9. **Google / email domain.** Google login of a fixture does not add roles,
   apps, or `platform:admin` beyond the trusted assignment store.

Negative checks:

- Flat `app_metadata.roles` / `apps` are ignored.
- `user_metadata` is ignored.
- A missing organization never implies `platform:admin`.

## Results (2026-12-25, main checkout follow-up)

This follow-up kept the Action source and documentation on
`dev/USM-10-auth0-issue-context-specific-claims-for-personal`. Live Auth0
dashboard login, Management API credentials, and fixture passwords were still
unavailable. Organization creation, fixture `app_metadata`, Action bind, and
decoded-token personas therefore remain operator steps. A local Action harness
confirmed scoped claim copy, including second-org `editor` grants and
suppressed `platform:admin` on organization sessions; that harness is not a
substitute for live Auth0 tokens. No tokens or secrets were written to git.

| Check | Result | Notes |
|---|---|---|
| Action source present | Pass | `docs/auth0-post-login-action.js` implements scoped `app_metadata.elaiz` grants, optional `org_id`, and namespaced claims on access and ID tokens. |
| README links the Action | Pass | README points at the Action file and this verification note. |
| Claim URLs unchanged | Pass | `docs/auth0-claims.md` keeps `https://elaiz.app/roles`, `permissions`, `apps`, and `org_id`. |
| Flat metadata ignored | Pass (source) | Action reads only `app_metadata.elaiz`. Local harness ignored leftover assignment fields outside `elaiz`. |
| Google / email / `user_metadata` ignored | Pass (source) | Action does not read those fields. |
| Personal session omits `org_id` | Pass (source) | No fallback to last organization or first membership. Local harness independent login omitted `org_id`. |
| Organization session uses `event.organization.id` | Pass (source) | Refresh may recover `elaiz_org_id` from refresh-token metadata only. |
| Platform `platform:admin` only without organization | Pass (source) | Organization sessions never copy `platform:admin`, including when `platform_granted` and the tenant Super Administrator role are both present. |
| Platform issuance is OR; API trust is AND | Pass (docs/source) | No-organization login copies `platform:admin` when `platform_granted` is true or the tenant Super Administrator role is present. The API still requires the token claim and a server-side grant. |
| Inactive / missing / mismatch yield empty grants | Pass (source) | Organization id stays set when an organization session exists. Local harness confirmed empty roles, permissions, and apps. |
| Second-org fixture pinned to editor | Pass (docs/source) | Fixture matrix and persona 2 require `editor`. Local harness second-org token carried `editor` and did not keep first-org `admin` grants. |
| `AUTH_MODE=auth0` JWT validation | USM-19 | Blank `AUTH0_DOMAIN` still fail-closes. A configured tenant validates RS256 Auth0 access tokens. See [USM-19 verification](auth0-usm-19-verification.md). |
| Existing pytest | Pass | `uv run pytest` in `services/user-admin-service`: 50 passed. |
| Development tenant reachable | Pass | `https://dev-cubicle-ninja.us.auth0.com/.well-known/openid-configuration` returned the Auth0 issuer. |
| Management API without token | Pass | `GET /api/v2/organizations` returned 401 Missing authentication. No deployment token was available. |
| USM authorize without organization | Pass | SPA **Sign in** and a direct authorize for the existing USM client redirected to Universal Login `/u/login` with email, password, and **Continue with Google**. |
| Auth0 dashboard | Operator | `https://manage.auth0.com/dashboard/us/dev-cubicle-ninja/organizations` redirected to Auth0 Dashboard login. Organizations list was not readable. |
| Organizations `elaiz-dev` and `elaiz-dev-b` created | Operator | Needs Auth0 dashboard or Management API access. Keep Cubicle Ninja. This tenant rejects organization names in `/authorize`, so existence cannot be probed without the generated `org_…` ids. |
| Fixture users and scoped `app_metadata` | Operator | Passwords stay in the operator secret store. Second-org member must hold `editor`. |
| Action deployed and bound on Login flow | Operator | Dashboard copy must match git. Deploy CLI is still clients/resourceServers only. |
| elaiz-dev admin access token | Operator | Decode locally, then discard. Expect `admin`, `usm` and `mul`, and the elaiz-dev `org_id`. |
| Second-org session | Operator | Expect `editor` for `elaiz-dev-b`. Must not keep elaiz-dev admin rights. |
| Independent sign-in | Operator | No fabricated `org_id` or admin grants. |
| Platform Super Administrator separately | Operator | `platform:admin` present; `org_id` omitted. |
| Missing / inactive / mismatched membership | Operator | Empty grants; no privilege leakage. |
| Context switch and silent refresh | Operator | Reauthorize to change context. |
| Google fixture login | Operator | Connection type must not add grants. Google consent was not completed; no Google password was available. |

Operator follow-up before the story is closed:

1. Create `elaiz-dev` and `elaiz-dev-b`. Leave Cubicle Ninja in place.
2. Add the fixture users from
   [auth0-apps.md](auth0-apps.md#fixture-matrix) and write scoped
   `app_metadata.elaiz`. Give the second-org member `editor` in
   `elaiz-dev-b`.
3. Paste, deploy, and bind
   [auth0-post-login-action.js](auth0-post-login-action.js).
4. Complete the persona rows above with redacted claim values only.
5. Confirm a valid Auth0 access token returns 200 on ping, and a DevAuth HS256
   token still returns 401 when `AUTH_MODE=auth0`.

Keep results redacted. Do not record emails, tokens, or secrets.
