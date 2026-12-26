export type AssignableRole = "viewer" | "editor" | "admin"

export const ROLE_OPTIONS: ReadonlyArray<{ value: AssignableRole; label: string }> = [
  { value: "viewer", label: "Viewer" },
  { value: "editor", label: "Editor" },
  { value: "admin", label: "Admin" },
]

const ROLE_PRECEDENCE: readonly AssignableRole[] = ["admin", "editor", "viewer"]

export const ADMIN_AUTHORITY_NOTE =
  "Administrator authority is managed by platform administrators (USM-32)."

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

export function roleEditPolicy({
  actor,
  permissions,
  currentRoles,
}: {
  actor: RoleActor
  permissions: readonly string[]
  currentRoles: readonly string[]
}): RoleEditPolicy {
  if (!permissions.includes("admin:roles")) {
    return {
      editable: false,
      options: [],
      reason: "You do not have permission to change roles.",
    }
  }
  if (actor === "platform") {
    return { editable: true, options: ["viewer", "editor", "admin"], reason: null }
  }
  if (currentRoles.includes("admin")) {
    return { editable: false, options: [], reason: ADMIN_AUTHORITY_NOTE }
  }
  return { editable: true, options: ["viewer", "editor"], reason: null }
}
