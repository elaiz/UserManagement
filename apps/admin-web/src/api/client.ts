import { apiBaseUrl } from "@/auth0-config"

export type AdminUser = {
  id: string
  email: string
  organization_id: string | null
  roles: string[]
  apps: string[]
  status: string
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
