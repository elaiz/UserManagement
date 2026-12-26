# Auth0 publish checklist

Use this list before inviting real people. Each line is a checkbox. USM-11 owns
the original rows. USM-30 adds the USM login-policy and Google rows. USM-10
adds Organizations fixtures and the post-login Action. Turning MFA on in
production can wait; the MFA row must still be reviewed.

- [ ] Tenant and domain recorded in the ticket and in the ignored root `.env`
- [ ] Auth0 application **Cubicle Ninja User Management** is a Single Page
      Application (dashboard name; older docs used **USM Admin (usm)**)
- [ ] Auth0 application **Cubicle Ninja MultiProcessor** is a Native application
      (dashboard name; older docs used **MUL Host (mul)**)
- [ ] USM callbacks, logout, and web origins include `http://localhost:5174`
      and `http://localhost:5174/callback`
- [ ] Production USM callbacks / logout / web origins: ________
- [ ] MUL Native callback `multiprocessor://callback` and PKCE noted
- [ ] API audience is `https://api.usm.elaiz.local`
- [ ] Organizations on; post-login Action deployed (USM-10)
- [ ] Organizations `elaiz-dev` and `elaiz-dev-b` exist; Cubicle Ninja was left
      in place; Membership On Authentication stays off
- [ ] Fixture users have scoped `app_metadata.elaiz` assignments; flat
      `app_metadata.roles` / `apps` are not used as token grants
- [ ] Post-login Action source matches
      [docs/auth0-post-login-action.js](auth0-post-login-action.js) and is bound
      on the Login flow
- [ ] Organization tokens carry only that membership; personal tokens omit
      `org_id`; platform tokens include `platform:admin` only on a
      no-organization Super Administrator session
- [ ] MFA plan reviewed (enable before non-dev users; optional on the free tenant)
- [ ] Management API M2M app for user-admin-service exists; client id stays in
      Key Vault later, not in git
- [ ] SPA display name is **UserManagement**, matching the running admin-web
      HTML title and on-page heading
- [ ] Universal Login branding uses the SPA display name **UserManagement**
- [ ] Logout returns through the registered root URL, then UserManagement
      sends a signed-out browser to `/login`. In development, Auth0 logout
      `returnTo` stays `http://localhost:5174`. Do not add `/login` to Auth0
      logout URLs unless that path is also registered. Production logout URL
      stays blank until approved.
- [ ] No secrets in git, browser code, or test evidence
- [ ] SPA Auth0 cache uses `localStorage` so the session survives reloads;
      XSS on the SPA origin could read those tokens (accepted trade-off; no
      client secret is stored)
- [ ] USM Login Experience is **Both** and **Prompt for Credentials**
      (`organization_usage: allow`, `organization_require_behavior: post_login_prompt`)
- [ ] USM client remains OIDC-conformant; PKCE, audience, and localhost:5174
      URLs are unchanged; no duplicate USM client was created
- [ ] MUL Login Experience was left unchanged by USM-30 (live Individuals /
      `organization_usage: deny`; do not expect stale USM-9 `require` /
      `pre_login_prompt`)
- [ ] Google / `google-oauth2` is enabled for Cubicle Ninja User Management
- [ ] Participating organizations have Google enabled and **Membership On
      Authentication** off
- [ ] Development tenant may use Auth0 Google developer keys; production uses
      operator-owned Google Web credentials stored only in Auth0
- [ ] Auth0 Google provider callback is `https://<AUTH0_DOMAIN>/login/callback`
- [ ] Google sign-in does not grant membership, organization admin, or
      `platform:admin`
