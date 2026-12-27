import { describe, expect, it } from "vitest"
import type { AdminUser, DirectoryEntry, DirectoryMembership } from "@/api/client"
import {
  accountDisableImpact,
  allowedAppsImpact,
  deactivateImpact,
  membershipSuspendImpact,
  remainingActiveAdmins,
  removeMembershipImpact,
  revokeAdminImpact,
} from "@/lib/impact"

const orgB = { name: "Org B" }

function membership(overrides: Partial<DirectoryMembership>): DirectoryMembership {
  return {
    organization_id: "org_b",
    organization_name: "Org B",
    organization_active: true,
    status: "active",
    roles: ["viewer"],
    apps: ["usm"],
    effective_apps: ["usm"],
    ...overrides,
  }
}

function entry(memberships: DirectoryMembership[]): DirectoryEntry {
  return {
    id: "dev|shared",
    email: "shared@example.com",
    account_status: "active",
    independent: memberships.length === 0,
    personal: { status: "active", roles: ["viewer"], apps: ["mul"] },
    memberships,
  }
}

function admin(id: string, status = "active", apps = ["usm"]): AdminUser {
  return { id, email: `${id}@example.com`, organization_id: "org_b", roles: ["admin"], apps, status }
}

describe("allowedAppsImpact", () => {
  it("needs no confirmation when nothing is removed", () => {
    expect(allowedAppsImpact(orgB, ["usm"], ["usm", "mul"])).toBeNull()
  })

  it("explains that stored grants stay but stop working", () => {
    const impact = allowedAppsImpact(orgB, ["usm", "mul"], ["usm"])
    expect(impact?.title).toContain("MultiProcessor")
    expect(impact?.description).toMatch(/stay in place but stop working/)
    expect(impact?.warnings).toEqual([])
  })

  it("warns when no app remains allowed", () => {
    expect(allowedAppsImpact(orgB, ["usm"], [])?.warnings).toHaveLength(1)
  })
})

describe("administrator warnings", () => {
  it("counts only other active admins with usm", () => {
    const admins = [admin("a"), admin("b", "disabled"), admin("c", "active", ["mul"]), admin("d")]
    expect(remainingActiveAdmins(admins, "a")).toBe(1)
    expect(remainingActiveAdmins(admins, "d")).toBe(1)
    expect(remainingActiveAdmins([admin("a")], "a")).toBe(0)
  })

  it("warns when revoking leaves no active admin", () => {
    expect(revokeAdminImpact(orgB, "a@example.com", 0).warnings[0]).toMatch(/no active administrator/)
    expect(revokeAdminImpact(orgB, "a@example.com", 1).warnings).toEqual([])
  })

  it("warns when removing the last admin membership", () => {
    const person = entry([membership({ roles: ["admin"] }), membership({ organization_id: "org_a", organization_name: "Org A" })])
    const impact = removeMembershipImpact(person, "org_b", 0)
    expect(impact.warnings.some((text) => /no active administrator/.test(text))).toBe(true)
    expect(impact.warnings.some((text) => /independent/.test(text))).toBe(false)
  })
})

describe("removeMembershipImpact", () => {
  it("warns when the person becomes independent", () => {
    const impact = removeMembershipImpact(entry([membership({})]), "org_b")
    expect(impact.warnings).toEqual(["This is the only membership. The person becomes independent."])
    expect(impact.description).toMatch(/Personal access, the account, and other memberships are not changed/)
  })
})

describe("account versus membership wording", () => {
  it("lists every membership and personal access for an account disable", () => {
    const person = entry([membership({}), membership({ organization_id: "org_a", organization_name: "Org A", status: "disabled" })])
    const impact = accountDisableImpact(person)
    expect(impact.description).toMatch(/everywhere/)
    expect(impact.details).toEqual([
      "Organization: Org B (active)",
      "Organization: Org A (disabled)",
      "Personal access (MultiProcessor)",
    ])
  })

  it("limits a membership suspension to one organization", () => {
    const impact = membershipSuspendImpact("shared@example.com", "Org B")
    expect(impact.description).toMatch(/^Access through Org B stops/)
    expect(impact.description).toMatch(/account are not changed/)
    expect(impact.confirmLabel).toBe("Suspend in Org B")
  })

  it("reports the member count for deactivation", () => {
    expect(deactivateImpact(orgB, 3).details).toEqual(["3 members are affected."])
    expect(deactivateImpact(orgB, 1).details).toEqual(["1 member is affected."])
    expect(deactivateImpact(orgB, null).details[0]).toMatch(/could not be loaded/)
  })
})
