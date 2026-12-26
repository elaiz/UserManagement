import { describe, expect, it } from "vitest"
import {
  ADMIN_AUTHORITY_NOTE,
  primaryRole,
  roleEditPolicy,
  rolesChanged,
  ROLE_OPTIONS,
} from "@/lib/roles"

const ORG_ADMIN_PERMISSIONS = ["admin:users", "admin:roles", "admin:apps"]
const PLATFORM_PERMISSIONS = ["platform:admin", ...ORG_ADMIN_PERMISSIONS]

describe("roleEditPolicy", () => {
  it("limits a delegated organization admin to viewer and editor for a non-admin target", () => {
    const policy = roleEditPolicy({
      actor: "organization",
      permissions: ORG_ADMIN_PERMISSIONS,
      currentRoles: ["viewer"],
    })
    expect(policy.editable).toBe(true)
    expect(policy.options).toEqual(["viewer", "editor"])
  })

  it("keeps an admin target read-only for a delegated organization admin", () => {
    const policy = roleEditPolicy({
      actor: "organization",
      permissions: ORG_ADMIN_PERMISSIONS,
      currentRoles: ["admin"],
    })
    expect(policy.editable).toBe(false)
    expect(policy.options).toEqual([])
    expect(policy.reason).toBe(ADMIN_AUTHORITY_NOTE)
  })

  it("is read-only when the caller lacks admin:roles", () => {
    for (const actor of ["organization", "platform"] as const) {
      const policy = roleEditPolicy({
        actor,
        permissions: ["admin:users"],
        currentRoles: ["viewer"],
      })
      expect(policy.editable).toBe(false)
      expect(policy.options).toEqual([])
    }
  })

  it("offers viewer, editor, and admin to a platform admin", () => {
    const policy = roleEditPolicy({
      actor: "platform",
      permissions: PLATFORM_PERMISSIONS,
      currentRoles: ["admin"],
    })
    expect(policy.editable).toBe(true)
    expect(policy.options).toEqual(["viewer", "editor", "admin"])
  })

  it("never offers platform authority", () => {
    const forbidden = ["platform:admin", "Super Administrator", "superadmin"]
    const offered = [
      ...ROLE_OPTIONS.map((option) => option.value),
      ...ROLE_OPTIONS.map((option) => option.label),
      ...roleEditPolicy({
        actor: "platform",
        permissions: PLATFORM_PERMISSIONS,
        currentRoles: ["viewer"],
      }).options,
      ...roleEditPolicy({
        actor: "organization",
        permissions: ORG_ADMIN_PERMISSIONS,
        currentRoles: ["viewer"],
      }).options,
    ]
    for (const value of forbidden) {
      expect(offered).not.toContain(value)
    }
  })
})

describe("primaryRole", () => {
  it("returns the highest role held", () => {
    expect(primaryRole(["viewer", "admin", "editor"])).toBe("admin")
    expect(primaryRole(["viewer", "editor"])).toBe("editor")
    expect(primaryRole(["viewer"])).toBe("viewer")
  })

  it("ignores unknown roles", () => {
    expect(primaryRole([])).toBeNull()
    expect(primaryRole(["platform:admin"])).toBeNull()
  })
})

describe("rolesChanged", () => {
  it("detects replacement of the role list", () => {
    expect(rolesChanged(["viewer"], ["viewer"])).toBe(false)
    expect(rolesChanged(["viewer"], ["editor"])).toBe(true)
    expect(rolesChanged(["viewer", "editor"], ["editor"])).toBe(true)
  })
})
