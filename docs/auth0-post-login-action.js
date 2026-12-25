/**
 * Auth0 post-login Action for USM and MUL (USM-10).
 *
 * Paste this file into the Auth0 Login / post-login flow. Keep the dashboard
 * copy identical to git. Do not put tenant secrets, client secrets, or tokens
 * in this file.
 *
 * Trusted source: event.user.app_metadata.elaiz (server-managed).
 * Ignored: user_metadata, Google/connection type, email, and email domain.
 * Flat app_metadata.roles / apps are never copied onto a token.
 *
 * Claim URLs stay the USM-7 contract:
 *   https://elaiz.app/roles
 *   https://elaiz.app/permissions
 *   https://elaiz.app/apps
 *   https://elaiz.app/org_id   (organization sessions only)
 */

const CLAIM_ROLES = "https://elaiz.app/roles";
const CLAIM_PERMISSIONS = "https://elaiz.app/permissions";
const CLAIM_APPS = "https://elaiz.app/apps";
const CLAIM_ORG_ID = "https://elaiz.app/org_id";

const ALLOWED_ROLES = ["viewer", "editor", "admin"];
const ALLOWED_APPS = ["usm", "mul"];
const REFRESH_ORG_KEY = "elaiz_org_id";

const PLATFORM_ROLE_NAMES = {
  "platform:admin": true,
  "super administrator": true,
  super_administrator: true,
  "super-administrator": true,
  superadministrator: true,
};

/**
 * @param {Event} event
 * @param {PostLoginAPI} api
 */
exports.onExecutePostLogin = async (event, api) => {
  const elaiz = readElaizAssignments(event);
  const orgId = resolveOrganizationId(event);

  persistRefreshOrganization(event, api, orgId);

  let roles = [];
  let apps = [];
  let permissions = [];

  if (orgId) {
    const assignment = lookupOrganizationAssignment(elaiz, orgId);
    if (isActiveAssignment(assignment)) {
      roles = normalizeRoles(assignment.roles);
      apps = normalizeApps(assignment.apps);
      permissions = permissionsForGrants(roles, apps);
    }
    // Missing, inactive, or mismatched membership: issue the login token with
    // empty grants and keep org_id so the API can deny on live membership.
    setContextClaims(api, { roles, permissions, apps, orgId });
    return;
  }

  const personal = elaiz && elaiz.personal;
  if (isActiveAssignment(personal)) {
    roles = normalizeRoles(personal.roles);
    apps = normalizeApps(personal.apps);
    permissions = permissionsForGrants(roles, apps);
  }

if (isPlatformSession(event, elaiz)) {
  permissions = uniquePreserve(
    permissions.concat([
      "platform:admin",
      "admin:users",
      "admin:roles",
      "admin:apps",
    ])
  );
}

  setContextClaims(api, { roles, permissions, apps, orgId: null });
};

function readElaizAssignments(event) {
  const appMetadata =
    event && event.user && event.user.app_metadata
      ? event.user.app_metadata
      : null;
  if (!appMetadata || typeof appMetadata !== "object") {
    return null;
  }
  const elaiz = appMetadata.elaiz;
  if (!elaiz || typeof elaiz !== "object") {
    return null;
  }
  return elaiz;
}

function resolveOrganizationId(event) {
  const fromEvent =
    event && event.organization && typeof event.organization.id === "string"
      ? event.organization.id.trim()
      : "";
  if (fromEvent) {
    return fromEvent;
  }

  // Silent refresh must keep the original organization. Recover only from
  // this refresh token's metadata, never from app_metadata or the last org.
  if (isRefreshExchange(event)) {
    const stored =
      event.refresh_token &&
      event.refresh_token.metadata &&
      event.refresh_token.metadata[REFRESH_ORG_KEY];
    if (typeof stored === "string" && stored.trim()) {
      return stored.trim();
    }
  }

  return "";
}

function persistRefreshOrganization(event, api, orgId) {
  if (!canWriteRefreshMetadata(event, api)) {
    return;
  }
  try {
    if (orgId) {
      api.refreshToken.setMetadata(REFRESH_ORG_KEY, String(orgId));
    } else if (typeof api.refreshToken.deleteMetadata === "function") {
      api.refreshToken.deleteMetadata(REFRESH_ORG_KEY);
    } else {
      api.refreshToken.setMetadata(REFRESH_ORG_KEY, null);
    }
  } catch (_err) {
    // Claims still issue from the current event. Refresh recovery is best-effort
    // when the tenant does not issue refresh tokens for this client.
  }
}

function canWriteRefreshMetadata(event, api) {
  if (!api || !api.refreshToken) {
    return false;
  }
  if (typeof api.refreshToken.setMetadata !== "function") {
    return false;
  }
  if (event && event.refresh_token) {
    return true;
  }
  if (isRefreshExchange(event)) {
    return true;
  }
  return requestedScopes(event).indexOf("offline_access") !== -1;
}

function isRefreshExchange(event) {
  const protocol =
    event && event.transaction && event.transaction.protocol
      ? event.transaction.protocol
      : "";
  if (protocol === "oauth2-refresh-token") {
    return true;
  }
  const grantType =
    event && event.request && event.request.body
      ? event.request.body.grant_type
      : "";
  return grantType === "refresh_token";
}

function requestedScopes(event) {
  const transactionScopes =
    event &&
    event.transaction &&
    Array.isArray(event.transaction.requested_scopes)
      ? event.transaction.requested_scopes
      : [];
  if (transactionScopes.length) {
    return transactionScopes.map(String);
  }
  const queryScope =
    event && event.request && event.request.query
      ? event.request.query.scope
      : "";
  const bodyScope =
    event && event.request && event.request.body
      ? event.request.body.scope
      : "";
  return String(queryScope || bodyScope || "")
    .split(/\s+/)
    .filter(Boolean);
}

function lookupOrganizationAssignment(elaiz, orgId) {
  if (!elaiz || !elaiz.organizations || typeof elaiz.organizations !== "object") {
    return null;
  }
  if (!Object.prototype.hasOwnProperty.call(elaiz.organizations, orgId)) {
    return null;
  }
  return elaiz.organizations[orgId];
}

function isActiveAssignment(assignment) {
  if (!assignment || typeof assignment !== "object") {
    return false;
  }
  return String(assignment.status || "")
    .trim()
    .toLowerCase() === "active";
}

function isPlatformSession(event, elaiz) {
  // Issuance is OR on a no-organization login: either the Auth0-side
  // platform_granted copy or the tenant Super Administrator role is enough
  // to copy platform:admin onto the token. Organization sessions never call
  // this function. The API still requires platform:admin AND its own
  // server-side grant (PlatformPrivilegePort.is_granted). A role-only
  // bootstrap can therefore mint a platform:admin token that the API
  // rejects until the server grant exists.
  if (elaiz && elaiz.platform_granted === true) {
    return true;
  }
  const roles =
    event && event.authorization && Array.isArray(event.authorization.roles)
      ? event.authorization.roles
      : [];
  for (let i = 0; i < roles.length; i += 1) {
    if (isPlatformPrivilegeName(roles[i])) {
      return true;
    }
  }
  return false;
}

function isPlatformPrivilegeName(value) {
  return Boolean(PLATFORM_ROLE_NAMES[String(value || "").trim().toLowerCase()]);
}

function normalizeRoles(values) {
  const roles = [];
  const seen = {};
  asArray(values).forEach((value) => {
    const role = String(value || "")
      .trim()
      .toLowerCase();
    if (ALLOWED_ROLES.indexOf(role) === -1 || seen[role]) {
      return;
    }
    seen[role] = true;
    roles.push(role);
  });
  return roles;
}

function normalizeApps(values) {
  const apps = [];
  const seen = {};
  asArray(values).forEach((value) => {
    const app = String(value || "")
      .trim()
      .toLowerCase();
    if (ALLOWED_APPS.indexOf(app) === -1 || seen[app]) {
      return;
    }
    seen[app] = true;
    apps.push(app);
  });
  return apps;
}

function permissionsForGrants(roles, apps) {
  const roleSet = {};
  roles.forEach((role) => {
    roleSet[role] = true;
  });
  const appSet = {};
  apps.forEach((app) => {
    appSet[app] = true;
  });

  const permissions = [];
  if (roleSet.editor || roleSet.admin) {
    permissions.push("media:submit");
    if (appSet.mul) {
      permissions.push("host:apps");
    }
  } else if (appSet.mul) {
    permissions.push("host:apps");
  }
  if (roleSet.admin) {
    permissions.push("admin:users", "admin:roles", "admin:apps");
  }
  return permissions;
}

function setContextClaims(api, claims) {
  const targets = [];
  if (api && api.accessToken) {
    targets.push(api.accessToken);
  }
  if (api && api.idToken) {
    targets.push(api.idToken);
  }
  targets.forEach((target) => {
    target.setCustomClaim(CLAIM_ROLES, claims.roles);
    target.setCustomClaim(CLAIM_PERMISSIONS, claims.permissions);
    target.setCustomClaim(CLAIM_APPS, claims.apps);
    if (claims.orgId) {
      target.setCustomClaim(CLAIM_ORG_ID, claims.orgId);
    }
  });
}

function asArray(value) {
  if (Array.isArray(value)) {
    return value;
  }
  if (typeof value === "string" && value.trim()) {
    return [value];
  }
  return [];
}

function uniquePreserve(values) {
  const out = [];
  const seen = {};
  values.forEach((value) => {
    if (!value || seen[value]) {
      return;
    }
    seen[value] = true;
    out.push(value);
  });
  return out;
}
