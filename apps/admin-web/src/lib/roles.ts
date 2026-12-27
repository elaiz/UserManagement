export type AssignableRole = "viewer" | "editor" | "admin"

export const ROLE_OPTIONS: ReadonlyArray<{ value: AssignableRole; label: string }> = [
  { value: "viewer", label: "Viewer" },
  { value: "editor", label: "Editor" },
  { value: "admin", label: "Admin" },
]

const ROLE_PRECEDENCE: readonly AssignableRole[] = ["admin", "editor", "viewer"]

export const ADMIN_AUTHORITY_NOTE =
  "Administrators are appointed and revoked by platform administrators on the organization page."

export const PERSONAL_ADMIN_NOTE =
  "This identity holds a personal admin role, which is not changed from this page."

export function roleLabel(role: string | null): string {
  return ROLE_OPTIONS.find((option) => option.value === role)?.label ?? "—"
}

export function primaryRole(roles: readonly string[]): AssignableRole | null {
  return ROLE_PRECEDENCE.find((role) => roles.includes(role)) ?? null
}

export function rolesChanged(current: readonly string[], next: readonly string[]): boolean {
  if (current.length !== next.length) {
    return true
  }
  return next.some((role) => !current.includes(role))
}

export type RoleActor = "organization" | "platform"

export type RoleEditPolicy = {
  editable: boolean
  options: AssignableRole[]
  reason: string | null
}

/**
 * Ordinary role edits offer Viewer and Editor only. Administrator authority is
 * granted and revoked through the organization administrators API (USM-32),
 * so an admin target is read-only for every caller.
 */
export function roleEditPolicy({
  actor,
  permissions,
  currentRoles,
  scope = "membership",
}: {
  actor: RoleActor
  permissions: readonly string[]
  currentRoles: readonly string[]
  scope?: "membership" | "personal"
}): RoleEditPolicy {
  if (!permissions.includes("admin:roles")) {
    return {
      editable: false,
      options: [],
      reason: "You do not have permission to change roles.",
    }
  }
  if (scope === "personal" && actor !== "platform") {
    return {
      editable: false,
      options: [],
      reason: "Personal access is managed by platform administrators.",
    }
  }
  if (currentRoles.includes("admin")) {
    return {
      editable: false,
      options: [],
      reason: scope === "personal" ? PERSONAL_ADMIN_NOTE : ADMIN_AUTHORITY_NOTE,
    }
  }
  return { editable: true, options: ["viewer", "editor"], reason: null }
}
