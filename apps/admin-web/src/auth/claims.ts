export const CLAIM_ROLES = "https://elaiz.app/roles"
export const CLAIM_PERMISSIONS = "https://elaiz.app/permissions"
export const CLAIM_APPS = "https://elaiz.app/apps"
export const CLAIM_ORG_ID = "https://elaiz.app/org_id"

export type AccessClaims = {
  sub: string
  email: string
  roles: string[]
  permissions: string[]
  apps: string[]
  orgId: string
}

function stringList(value: unknown): string[] {
  if (!Array.isArray(value)) {
    return []
  }
  return value.map((item) => String(item))
}

export function claimsFromRecord(record: Record<string, unknown> | null | undefined): AccessClaims {
  const source = record ?? {}
  return {
    sub: String(source.sub ?? ""),
    email: String(source.email ?? ""),
    roles: stringList(source[CLAIM_ROLES]),
    permissions: stringList(source[CLAIM_PERMISSIONS]),
    apps: stringList(source[CLAIM_APPS]),
    orgId: String(source[CLAIM_ORG_ID] ?? ""),
  }
}

export function decodeJwtPayload(token: string): Record<string, unknown> {
  const parts = token.split(".")
  if (parts.length < 2) {
    throw new Error("Invalid token")
  }
  const payload = parts[1].replace(/-/g, "+").replace(/_/g, "/")
  const padded = payload + "=".repeat((4 - (payload.length % 4)) % 4)
  const json = atob(padded)
  const parsed: unknown = JSON.parse(json)
  if (!parsed || typeof parsed !== "object") {
    throw new Error("Invalid token payload")
  }
  return parsed as Record<string, unknown>
}

export function isOrganizationAdmin(claims: AccessClaims): boolean {
  return (
    Boolean(claims.orgId) &&
    claims.roles.includes("admin") &&
    claims.apps.includes("usm") &&
    claims.permissions.includes("admin:users")
  )
}

export function isPlatformAdmin(claims: AccessClaims): boolean {
  return !claims.orgId && claims.permissions.includes("platform:admin")
}

export function canOpenAdminDashboard(claims: AccessClaims): boolean {
  return isOrganizationAdmin(claims) || isPlatformAdmin(claims)
}
