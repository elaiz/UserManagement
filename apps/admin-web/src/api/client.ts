import { apiBaseUrl } from "@/auth0-config"

export type AdminUser = {
  id: string
  email: string
  organization_id: string | null
  roles: string[]
  apps: string[]
  status: string
}

export type AdminSession = {
  sub: string
  email: string
  roles: string[]
  permissions: string[]
  apps: string[]
  org_id: string | null
}

export type PlatformOrganization = {
  id: string
  name: string
  slug: string
  active: boolean
  allowed_apps: string[]
}

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function parseError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { message?: string; error?: string }
    return body.message || body.error || response.statusText
  } catch {
    return response.statusText
  }
}

export async function apiRequest<T>(
  path: string,
  accessToken: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`${apiBaseUrl()}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${accessToken}`,
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  })
  if (!response.ok) {
    throw new ApiError(response.status, await parseError(response))
  }
  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

export function getSession(accessToken: string): Promise<AdminSession> {
  return apiRequest<AdminSession>("/v1/admin/session", accessToken)
}

export function listPlatformOrganizations(
  accessToken: string,
): Promise<PlatformOrganization[]> {
  return apiRequest<PlatformOrganization[]>("/v1/platform/organizations", accessToken)
}

export function listOrganizationUsers(accessToken: string): Promise<AdminUser[]> {
  return apiRequest<AdminUser[]>("/v1/admin/users", accessToken)
}

export function listPlatformUsers(
  accessToken: string,
  organizationId?: string,
): Promise<AdminUser[]> {
  const query = organizationId
    ? `?organization_id=${encodeURIComponent(organizationId)}`
    : ""
  return apiRequest<AdminUser[]>(`/v1/platform/users${query}`, accessToken)
}

export function inviteOrganizationUser(
  accessToken: string,
  body: { email: string; organization_id: string; roles: string[]; apps: string[] },
): Promise<AdminUser> {
  return apiRequest<AdminUser>("/v1/admin/users", accessToken, {
    method: "POST",
    body: JSON.stringify(body),
  })
}

export function invitePlatformUser(
  accessToken: string,
  body: {
    email: string
    organization_id: string | null
    roles: string[]
    apps: string[]
  },
): Promise<AdminUser> {
  return apiRequest<AdminUser>("/v1/platform/users", accessToken, {
    method: "POST",
    body: JSON.stringify(body),
  })
}

export function replaceOrganizationUserRoles(
  accessToken: string,
  userId: string,
  roles: string[],
): Promise<AdminUser> {
  return apiRequest<AdminUser>(
    `/v1/admin/users/${encodeURIComponent(userId)}/roles`,
    accessToken,
    { method: "PUT", body: JSON.stringify({ roles }) },
  )
}

export function replacePlatformUserRoles(
  accessToken: string,
  userId: string,
  organizationId: string | null,
  roles: string[],
): Promise<AdminUser> {
  return apiRequest<AdminUser>(
    `/v1/platform/users/${encodeURIComponent(userId)}/roles`,
    accessToken,
    {
      method: "PUT",
      body: JSON.stringify({ organization_id: organizationId, roles }),
    },
  )
}

export function replaceOrganizationUserApps(
  accessToken: string,
  userId: string,
  apps: string[],
): Promise<AdminUser> {
  return apiRequest<AdminUser>(
    `/v1/admin/users/${encodeURIComponent(userId)}/apps`,
    accessToken,
    { method: "PUT", body: JSON.stringify({ apps }) },
  )
}

/** `organizationId` null targets the identity's personal grants. */
export function replacePlatformUserApps(
  accessToken: string,
  userId: string,
  organizationId: string | null,
  apps: string[],
): Promise<AdminUser> {
  return apiRequest<AdminUser>(
    `/v1/platform/users/${encodeURIComponent(userId)}/apps`,
    accessToken,
    {
      method: "PUT",
      body: JSON.stringify({ organization_id: organizationId, apps }),
    },
  )
}

export type AccessScope =
  | { scope: "membership"; organization_id: string }
  | { scope: "account" }

function scopedAccessChange(
  accessToken: string,
  path: string,
  body: AccessScope,
): Promise<void> {
  return apiRequest<void>(path, accessToken, {
    method: "POST",
    body: JSON.stringify(body),
  })
}

export function disableOrganizationMembership(
  accessToken: string,
  userId: string,
  organizationId: string,
): Promise<void> {
  return scopedAccessChange(
    accessToken,
    `/v1/admin/users/${encodeURIComponent(userId)}/disable`,
    { scope: "membership", organization_id: organizationId },
  )
}

export function enableOrganizationMembership(
  accessToken: string,
  userId: string,
  organizationId: string,
): Promise<void> {
  return scopedAccessChange(
    accessToken,
    `/v1/admin/users/${encodeURIComponent(userId)}/enable`,
    { scope: "membership", organization_id: organizationId },
  )
}

export function disablePlatformUser(
  accessToken: string,
  userId: string,
  scope: AccessScope,
): Promise<void> {
  return scopedAccessChange(
    accessToken,
    `/v1/platform/users/${encodeURIComponent(userId)}/disable`,
    scope,
  )
}

export function enablePlatformUser(
  accessToken: string,
  userId: string,
  scope: AccessScope,
): Promise<void> {
  return scopedAccessChange(
    accessToken,
    `/v1/platform/users/${encodeURIComponent(userId)}/enable`,
    scope,
  )
}

export type DirectoryScope = "all" | "independent" | "organization"

export type DirectoryMembership = {
  organization_id: string
  organization_name: string | null
  organization_active: boolean
  status: string
  roles: string[]
  apps: string[]
  effective_apps: string[]
}

export type DirectoryEntry = {
  id: string
  email: string
  account_status: string
  independent: boolean
  personal: { status: string; roles: string[]; apps: string[] }
  memberships: DirectoryMembership[]
}

export type DirectoryPage = {
  items: DirectoryEntry[]
  total: number
  offset: number
  limit: number
}

export type DirectoryQuery = {
  scope: DirectoryScope
  organization_id?: string
  q?: string
  offset?: number
  limit?: number
}

export function searchDirectory(
  accessToken: string,
  query: DirectoryQuery,
): Promise<DirectoryPage> {
  const params = new URLSearchParams({ scope: query.scope })
  if (query.scope === "organization" && query.organization_id) {
    params.set("organization_id", query.organization_id)
  }
  if (query.q) {
    params.set("q", query.q)
  }
  if (query.offset !== undefined) {
    params.set("offset", String(query.offset))
  }
  if (query.limit !== undefined) {
    params.set("limit", String(query.limit))
  }
  return apiRequest<DirectoryPage>(`/v1/platform/identities?${params}`, accessToken)
}

export function getIdentity(accessToken: string, userId: string): Promise<DirectoryEntry> {
  return apiRequest<DirectoryEntry>(
    `/v1/platform/identities/${encodeURIComponent(userId)}`,
    accessToken,
  )
}

export function onboardIdentity(
  accessToken: string,
  body: { email: string; subject?: string; roles: string[]; apps: string[] },
): Promise<DirectoryEntry> {
  return apiRequest<DirectoryEntry>("/v1/platform/identities", accessToken, {
    method: "POST",
    body: JSON.stringify(body),
  })
}

export function attachMembership(
  accessToken: string,
  userId: string,
  body: {
    organization_id: string
    roles: string[]
    apps: string[]
    status?: "invited" | "active"
  },
): Promise<DirectoryEntry> {
  return apiRequest<DirectoryEntry>(
    `/v1/platform/identities/${encodeURIComponent(userId)}/memberships`,
    accessToken,
    { method: "POST", body: JSON.stringify(body) },
  )
}

export function removeMembership(
  accessToken: string,
  userId: string,
  organizationId: string,
): Promise<void> {
  return apiRequest<void>(
    `/v1/platform/identities/${encodeURIComponent(userId)}/memberships/${encodeURIComponent(organizationId)}`,
    accessToken,
    { method: "DELETE" },
  )
}

function organizationPath(organizationId: string, suffix = ""): string {
  return `/v1/platform/organizations/${encodeURIComponent(organizationId)}${suffix}`
}

export function getOrganization(
  accessToken: string,
  organizationId: string,
): Promise<PlatformOrganization> {
  return apiRequest<PlatformOrganization>(organizationPath(organizationId), accessToken)
}

export function createOrganization(
  accessToken: string,
  body: { name: string; allowed_apps: string[] },
): Promise<PlatformOrganization> {
  return apiRequest<PlatformOrganization>("/v1/platform/organizations", accessToken, {
    method: "POST",
    body: JSON.stringify(body),
  })
}

export function renameOrganization(
  accessToken: string,
  organizationId: string,
  name: string,
): Promise<PlatformOrganization> {
  return apiRequest<PlatformOrganization>(organizationPath(organizationId), accessToken, {
    method: "PATCH",
    body: JSON.stringify({ name }),
  })
}

export function deactivateOrganization(
  accessToken: string,
  organizationId: string,
): Promise<PlatformOrganization> {
  return apiRequest<PlatformOrganization>(
    organizationPath(organizationId, "/deactivate"),
    accessToken,
    { method: "POST" },
  )
}

export function reactivateOrganization(
  accessToken: string,
  organizationId: string,
): Promise<PlatformOrganization> {
  return apiRequest<PlatformOrganization>(
    organizationPath(organizationId, "/reactivate"),
    accessToken,
    { method: "POST" },
  )
}

export function setOrganizationAllowedApps(
  accessToken: string,
  organizationId: string,
  allowedApps: string[],
): Promise<PlatformOrganization> {
  return apiRequest<PlatformOrganization>(
    organizationPath(organizationId, "/allowed-apps"),
    accessToken,
    { method: "PATCH", body: JSON.stringify({ allowed_apps: allowedApps }) },
  )
}

export function listOrganizationAdmins(
  accessToken: string,
  organizationId: string,
): Promise<AdminUser[]> {
  return apiRequest<AdminUser[]>(
    organizationPath(organizationId, "/administrators"),
    accessToken,
  )
}

export function designateOrganizationAdmin(
  accessToken: string,
  organizationId: string,
  userId: string,
): Promise<AdminUser> {
  return apiRequest<AdminUser>(
    organizationPath(organizationId, "/administrators"),
    accessToken,
    { method: "POST", body: JSON.stringify({ user_id: userId }) },
  )
}

export function revokeOrganizationAdmin(
  accessToken: string,
  organizationId: string,
  userId: string,
): Promise<AdminUser> {
  return apiRequest<AdminUser>(
    organizationPath(organizationId, `/administrators/${encodeURIComponent(userId)}`),
    accessToken,
    { method: "DELETE" },
  )
}
