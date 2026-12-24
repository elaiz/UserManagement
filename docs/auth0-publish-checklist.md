# Auth0 publish checklist

Use this list before inviting real people. Each line is a checkbox. USM-11 owns
the original rows. USM-30 adds the USM login-policy and Google rows. Turning MFA
on in production can wait; the MFA row must still be reviewed.

- [ ] Tenant and domain recorded in the ticket and in the ignored root `.env`
- [ ] **Cubicle Ninja User Management** is a Single Page Application
- [ ] **Cubicle Ninja MultiProcessor** is a Native application
- [ ] USM callbacks, logout, and web origins include `http://localhost:5174`
      and `http://localhost:5174/callback`; production HTTPS URLs filled or
      explicitly deferred
- [ ] MUL Native callback `multiprocessor://callback` and PKCE noted
- [ ] API audience is `https://api.usm.elaiz.local`
- [ ] Organizations on; post-login Action deployed (USM-10)
- [ ] MFA plan reviewed (enable before non-dev users; optional on the free tenant)
- [ ] Management API M2M app for user-admin-service exists; client id stays in
      Key Vault later, not in git
- [ ] Universal Login branding uses the SPA display name
      **Cubicle Ninja User Management**
- [ ] Logout returns to `http://localhost:5174` in development; production
      logout returns to the approved site origin (`/login` once USM-19 exists)
- [ ] No secrets in git, browser code, or test evidence
- [ ] USM Login Experience is **Both** and **Prompt for Credentials**
      (`organization_usage: allow`, `organization_require_behavior: post_login_prompt`)
- [ ] USM client remains OIDC-conformant; PKCE, audience, and localhost:5174
      URLs are unchanged; no duplicate USM client was created
- [ ] MUL Login Experience was left unchanged by USM-30
- [ ] Google / `google-oauth2` is enabled for Cubicle Ninja User Management
- [ ] Participating organizations have Google enabled and **Membership On
      Authentication** off
- [ ] Development tenant may use Auth0 Google developer keys; production uses
      operator-owned Google Web credentials stored only in Auth0
- [ ] Auth0 Google provider callback is `https://<AUTH0_DOMAIN>/login/callback`
- [ ] Google sign-in does not grant membership, organization admin, or
      `platform:admin`
