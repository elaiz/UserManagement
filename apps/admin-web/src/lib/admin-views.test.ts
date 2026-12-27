import { describe, expect, it } from "vitest"
import type { AdminContext } from "@/lib/admin-context"
import { navItems, platformViewsAllowed, scopeLabel } from "@/lib/admin-views"

const nonPlatform: AdminContext[] = [
  { kind: "loading" },
  { kind: "organization", organizationId: "org_local" },
  { kind: "stale", sessionOrgId: "org_a", claimsOrgId: "org_b" },
  { kind: "denied", status: 403, message: "Forbidden" },
  { kind: "none" },
]

describe("platformViewsAllowed", () => {
  it("is true only for a validated platform context", () => {
    expect(platformViewsAllowed({ kind: "platform", organizationId: null })).toBe(true)
    expect(platformViewsAllowed({ kind: "platform", organizationId: "org_local" })).toBe(true)
  })

  it.each(nonPlatform)("is false for $kind", (ctx) => {
    expect(platformViewsAllowed(ctx)).toBe(false)
  })
})

describe("navItems", () => {
  it.each(nonPlatform)("shows only Members for $kind", (ctx) => {
    expect(navItems(ctx).map((item) => item.label)).toEqual(["Members"])
    expect(navItems(ctx).some((item) => item.to.startsWith("/people"))).toBe(false)
    expect(navItems(ctx).some((item) => item.to.startsWith("/organizations"))).toBe(false)
  })

  it("adds Organizations and All People for platform", () => {
    const items = navItems({ kind: "platform", organizationId: "org_local" })
    expect(items).toEqual([
      { to: "/users?org=org_local", label: "Members" },
      { to: "/organizations", label: "Organizations" },
      { to: "/people", label: "All People" },
    ])
  })
})

describe("scopeLabel", () => {
  it("names each scope in text", () => {
    expect(scopeLabel("personal")).toBe("Personal")
    expect(scopeLabel("organization", "Org B")).toBe("Organization: Org B")
    expect(scopeLabel("organization")).toBe("Organization")
    expect(scopeLabel("platform")).toBe("Platform")
  })
})
