import { describe, expect, it } from "vitest"
import type { DirectoryEntry } from "@/api/client"
import {
  DEFAULT_FILTERS,
  PAGE_SIZE,
  hasNextPage,
  membershipSummary,
  pageSummary,
  parseDirectoryFilters,
  queryKey,
  serializeDirectoryFilters,
  toApiQuery,
  updateFilters,
} from "@/lib/directory-query"

const parse = (query: string) => parseDirectoryFilters(new URLSearchParams(query))

describe("parseDirectoryFilters", () => {
  it("defaults to all, first page", () => {
    expect(parse("")).toEqual(DEFAULT_FILTERS)
  })

  it("falls back to all for an unknown scope", () => {
    expect(parse("scope=everyone").scope).toBe("all")
  })

  it("ignores org unless scope is organization", () => {
    expect(parse("scope=independent&org=org_a").org).toBe("")
    expect(parse("scope=organization&org=org_a").org).toBe("org_a")
  })

  it("rejects negative or non-numeric pages", () => {
    expect(parse("page=-2").page).toBe(0)
    expect(parse("page=abc").page).toBe(0)
    expect(parse("page=3").page).toBe(3)
  })

  it("round-trips through serialize", () => {
    const filters = { scope: "organization" as const, org: "org_b", q: "ann", page: 2 }
    expect(parseDirectoryFilters(serializeDirectoryFilters(filters))).toEqual(filters)
    expect(serializeDirectoryFilters(DEFAULT_FILTERS).toString()).toBe("")
  })
})

describe("toApiQuery", () => {
  it("sends no request for organization scope without an organization", () => {
    expect(toApiQuery({ ...DEFAULT_FILTERS, scope: "organization" })).toBeNull()
  })

  it("computes offset from the page", () => {
    expect(toApiQuery({ ...DEFAULT_FILTERS, page: 2 })).toEqual({
      scope: "all",
      offset: 2 * PAGE_SIZE,
      limit: PAGE_SIZE,
    })
  })

  it("includes organization_id and q only when relevant", () => {
    expect(
      toApiQuery({ scope: "organization", org: "org_b", q: "ann", page: 0 }),
    ).toEqual({ scope: "organization", organization_id: "org_b", q: "ann", offset: 0, limit: PAGE_SIZE })
    expect(toApiQuery({ ...DEFAULT_FILTERS, scope: "independent" })).not.toHaveProperty(
      "organization_id",
    )
  })
})

describe("updateFilters", () => {
  const onPage3 = { scope: "all" as const, org: "", q: "", page: 3 }

  it("resets the page when scope, organization, or search changes", () => {
    expect(updateFilters(onPage3, { scope: "independent" }).page).toBe(0)
    expect(updateFilters(onPage3, { q: "ann" }).page).toBe(0)
    expect(
      updateFilters({ ...onPage3, scope: "organization", org: "org_a" }, { org: "org_b" }).page,
    ).toBe(0)
  })

  it("keeps the page for a page-only change", () => {
    expect(updateFilters(onPage3, { page: 4 }).page).toBe(4)
    expect(updateFilters(onPage3, { q: "" }).page).toBe(3)
  })

  it("drops the organization when leaving organization scope", () => {
    const next = updateFilters({ ...onPage3, scope: "organization", org: "org_a" }, { scope: "all" })
    expect(next.org).toBe("")
  })

  it("changes the query key for every filter change", () => {
    expect(queryKey(onPage3)).not.toBe(queryKey(updateFilters(onPage3, { page: 4 })))
    expect(queryKey(onPage3)).not.toBe(queryKey(updateFilters(onPage3, { q: "x" })))
  })
})

describe("paging", () => {
  it("summarizes the visible range", () => {
    expect(pageSummary(60, 25, 25)).toBe("Showing 26–50 of 60")
    expect(pageSummary(60, 50, 10)).toBe("Showing 51–60 of 60")
    expect(pageSummary(0, 0, 0)).toBe("No people match these filters.")
  })

  it("knows when another page exists", () => {
    expect(hasNextPage(60, 25, 25)).toBe(true)
    expect(hasNextPage(60, 50, 10)).toBe(false)
  })
})

describe("membershipSummary", () => {
  const base: DirectoryEntry = {
    id: "dev|x",
    email: "x@example.com",
    account_status: "active",
    independent: true,
    personal: { status: "active", roles: [], apps: [] },
    memberships: [],
  }

  it("labels independent identities", () => {
    expect(membershipSummary(base)).toBe("Independent")
  })

  it("lists every organization with non-active status", () => {
    const entry: DirectoryEntry = {
      ...base,
      independent: false,
      memberships: [
        { organization_id: "org_a", organization_name: "Org A", organization_active: true, status: "active", roles: [], apps: [], effective_apps: [] },
        { organization_id: "org_b", organization_name: null, organization_active: true, status: "disabled", roles: [], apps: [], effective_apps: [] },
      ],
    }
    expect(membershipSummary(entry)).toBe("Org A, org_b (disabled)")
  })
})
