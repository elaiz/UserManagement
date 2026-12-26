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
  organizationId: string,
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
