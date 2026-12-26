import { isOrganizationAdmin, isPlatformAdmin, type AccessClaims } from "@/auth/claims"

export type SessionFailure = { status: number; message: string }

export type AdminContext =
  | { kind: "loading" }
  | { kind: "organization"; organizationId: string }
  | { kind: "platform"; organizationId: string | null }
  | { kind: "stale"; sessionOrgId: string; claimsOrgId: string }
  | { kind: "denied"; status: number; message: string }
  | { kind: "none" }

/**
 * Resolve the active administration context from the server-validated session
 * (`GET /v1/admin/session`) and the signed-in claims. `sessionOrgId` is
 * `undefined` while the session check is still in flight.
 */
export function resolveAdminContext({
  claims,
  sessionOrgId,
  sessionError,
  urlOrg,
}: {
  claims: AccessClaims
  sessionOrgId: string | null | undefined
  sessionError: SessionFailure | null
  urlOrg: string | null
}): AdminContext {
  if (sessionError) {
    return { kind: "denied", status: sessionError.status, message: sessionError.message }
  }
  if (sessionOrgId === undefined) {
    return { kind: "loading" }
  }
  const serverOrg = sessionOrgId ?? ""
  if (serverOrg !== claims.orgId) {
    return { kind: "stale", sessionOrgId: serverOrg, claimsOrgId: claims.orgId }
  }
  if (isPlatformAdmin(claims)) {
    return { kind: "platform", organizationId: urlOrg?.trim() || null }
  }
  if (isOrganizationAdmin(claims)) {
    return { kind: "organization", organizationId: serverOrg }
  }
  return { kind: "none" }
}

export function activeOrganizationId(ctx: AdminContext): string | null {
  if (ctx.kind === "organization" || ctx.kind === "platform") {
    return ctx.organizationId
  }
  return null
}

export function contextKey(ctx: AdminContext): string {
  switch (ctx.kind) {
    case "organization":
    case "platform":
      return `${ctx.kind}:${ctx.organizationId ?? ""}`
    case "stale":
      return `stale:${ctx.sessionOrgId}:${ctx.claimsOrgId}`
    case "denied":
      return `denied:${ctx.status}`
    default:
      return ctx.kind
  }
}

export function userDetailPath(userId: string, organizationId: string): string {
  return `/users/${encodeURIComponent(userId)}?org=${encodeURIComponent(organizationId)}`
}

export function usersListPath(ctx: AdminContext): string {
  if (ctx.kind === "platform" && ctx.organizationId) {
    return `/users?org=${encodeURIComponent(ctx.organizationId)}`
  }
  return "/users"
}

export function detailScopeAllowed(ctx: AdminContext, urlOrg: string | null): boolean {
  const active = activeOrganizationId(ctx)
  const requested = urlOrg?.trim() ?? ""
  return Boolean(active) && requested === active
}
