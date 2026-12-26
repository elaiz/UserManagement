import { describe, expect, it } from "vitest"
import type { AccessClaims } from "@/auth/claims"
import {
  activeOrganizationId,
  contextKey,
  detailScopeAllowed,
  resolveAdminContext,
  userDetailPath,
} from "@/lib/admin-context"

const orgAdminClaims: AccessClaims = {
  sub: "dev|admin",
  email: "dev-admin@local",
  roles: ["admin"],
  permissions: ["admin:users", "admin:roles", "admin:apps"],
  apps: ["usm", "mul"],
  orgId: "org_local",
}

const platformClaims: AccessClaims = {
  sub: "dev|platform",
  email: "dev-platform@local",
  roles: ["admin"],
  permissions: ["platform:admin", "admin:users", "admin:roles", "admin:apps"],
  apps: ["usm"],
  orgId: "",
}

describe("resolveAdminContext", () => {
  it("uses the validated token org for an organization admin", () => {
    const ctx = resolveAdminContext({
      claims: orgAdminClaims,
      sessionOrgId: "org_local",
      sessionError: null,
      urlOrg: "org_other",
    })
    expect(ctx).toEqual({ kind: "organization", organizationId: "org_local" })
  })

  it("is stale when the session org differs from the claims org", () => {
    const ctx = resolveAdminContext({
      claims: orgAdminClaims,
      sessionOrgId: "org_other",
      sessionError: null,
      urlOrg: null,
    })
    expect(ctx.kind).toBe("stale")
    expect(activeOrganizationId(ctx)).toBeNull()
  })

  it("is stale when a platform session unexpectedly carries an org", () => {
    const ctx = resolveAdminContext({
      claims: platformClaims,
      sessionOrgId: "org_local",
      sessionError: null,
      urlOrg: "org_local",
    })
    expect(ctx.kind).toBe("stale")
  })

  it("gives a platform admin with no ?org a null organization, so nothing is listed", () => {
    const ctx = resolveAdminContext({
      claims: platformClaims,
      sessionOrgId: null,
      sessionError: null,
      urlOrg: null,
    })
    expect(ctx).toEqual({ kind: "platform", organizationId: null })
    expect(activeOrganizationId(ctx)).toBeNull()
  })

  it("uses ?org as the platform admin's active organization", () => {
    const ctx = resolveAdminContext({
      claims: platformClaims,
      sessionOrgId: null,
      sessionError: null,
      urlOrg: "org_local",
    })
    expect(activeOrganizationId(ctx)).toBe("org_local")
  })

  it("is denied when the session check fails", () => {
    const ctx = resolveAdminContext({
      claims: orgAdminClaims,
      sessionOrgId: undefined,
      sessionError: { status: 403, message: "Membership is suspended" },
      urlOrg: null,
    })
    expect(ctx).toEqual({ kind: "denied", status: 403, message: "Membership is suspended" })
  })

  it("is loading until the session check completes", () => {
    const ctx = resolveAdminContext({
      claims: orgAdminClaims,
      sessionOrgId: undefined,
      sessionError: null,
      urlOrg: null,
    })
    expect(ctx.kind).toBe("loading")
  })
})

describe("detailScopeAllowed", () => {
  const orgCtx = { kind: "organization", organizationId: "org_local" } as const

  it("allows only the active organization", () => {
    expect(detailScopeAllowed(orgCtx, "org_local")).toBe(true)
    expect(detailScopeAllowed(orgCtx, "org_other")).toBe(false)
    expect(detailScopeAllowed(orgCtx, null)).toBe(false)
    expect(detailScopeAllowed(orgCtx, "")).toBe(false)
  })

  it("rejects stale, denied, loading, and empty platform contexts", () => {
    expect(
      detailScopeAllowed(
        { kind: "stale", sessionOrgId: "org_local", claimsOrgId: "org_other" },
        "org_local",
      ),
    ).toBe(false)
    expect(
      detailScopeAllowed({ kind: "denied", status: 403, message: "" }, "org_local"),
    ).toBe(false)
    expect(detailScopeAllowed({ kind: "loading" }, "org_local")).toBe(false)
    expect(detailScopeAllowed({ kind: "platform", organizationId: null }, null)).toBe(false)
  })
})

describe("contextKey", () => {
  it("changes whenever the active organization changes", () => {
    const first = contextKey({ kind: "platform", organizationId: "org_local" })
    const second = contextKey({ kind: "platform", organizationId: "org_other" })
    const none = contextKey({ kind: "platform", organizationId: null })
    expect(new Set([first, second, none]).size).toBe(3)
  })

  it("differs between organization, platform, stale, and denied contexts", () => {
    const keys = [
      contextKey({ kind: "organization", organizationId: "org_local" }),
      contextKey({ kind: "platform", organizationId: "org_local" }),
      contextKey({ kind: "stale", sessionOrgId: "org_local", claimsOrgId: "org_other" }),
      contextKey({ kind: "denied", status: 403, message: "" }),
    ]
    expect(new Set(keys).size).toBe(keys.length)
  })
})

describe("userDetailPath", () => {
  it("encodes user ids that contain a pipe", () => {
    expect(userDetailPath("dev|admin", "org_local")).toBe(
      "/users/dev%7Cadmin?org=org_local",
    )
  })
})
