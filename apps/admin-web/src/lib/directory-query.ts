import type { DirectoryEntry, DirectoryQuery, DirectoryScope } from "@/api/client"

export const PAGE_SIZE = 25

const SCOPES: readonly DirectoryScope[] = ["all", "independent", "organization"]

export type DirectoryFilters = {
  scope: DirectoryScope
  /** Only meaningful when scope is "organization". */
  org: string
  q: string
  page: number
}

export const DEFAULT_FILTERS: DirectoryFilters = { scope: "all", org: "", q: "", page: 0 }

export function parseDirectoryFilters(params: URLSearchParams): DirectoryFilters {
  const rawScope = params.get("scope")?.trim().toLowerCase() ?? ""
  const scope = SCOPES.find((value) => value === rawScope) ?? "all"
  const org = scope === "organization" ? (params.get("org")?.trim() ?? "") : ""
  const q = params.get("q")?.trim() ?? ""
  const rawPage = Number.parseInt(params.get("page") ?? "", 10)
  const page = Number.isFinite(rawPage) && rawPage > 0 ? rawPage : 0
  return { scope, org, q, page }
}

/** Defaults are omitted so the URL stays short. */
export function serializeDirectoryFilters(filters: DirectoryFilters): URLSearchParams {
  const params = new URLSearchParams()
  if (filters.scope !== "all") {
    params.set("scope", filters.scope)
  }
  if (filters.scope === "organization" && filters.org) {
    params.set("org", filters.org)
  }
  if (filters.q) {
    params.set("q", filters.q)
  }
  if (filters.page > 0) {
    params.set("page", String(filters.page))
  }
  return params
}

/** Changing scope, organization, or search returns to the first page. */
export function updateFilters(
  current: DirectoryFilters,
  patch: Partial<DirectoryFilters>,
): DirectoryFilters {
  const next = { ...current, ...patch }
  if (next.scope !== "organization") {
    next.org = ""
  }
  next.q = next.q.trim()
  const filterChanged =
    next.scope !== current.scope || next.org !== current.org || next.q !== current.q
  if (filterChanged && patch.page === undefined) {
    next.page = 0
  }
  next.page = Math.max(0, next.page)
  return next
}

/** Null means the filters are incomplete and no request should be sent. */
export function toApiQuery(filters: DirectoryFilters): DirectoryQuery | null {
  if (filters.scope === "organization" && !filters.org) {
    return null
  }
  const query: DirectoryQuery = {
    scope: filters.scope,
    offset: filters.page * PAGE_SIZE,
    limit: PAGE_SIZE,
  }
  if (filters.scope === "organization") {
    query.organization_id = filters.org
  }
  if (filters.q) {
    query.q = filters.q
  }
  return query
}

export function queryKey(filters: DirectoryFilters): string {
  return `${filters.scope}|${filters.org}|${filters.q}|${filters.page}`
}

export function pageSummary(total: number, offset: number, count: number): string {
  if (total === 0 || count === 0) {
    return "No people match these filters."
  }
  return `Showing ${offset + 1}–${offset + count} of ${total}`
}

export function hasNextPage(total: number, offset: number, count: number): boolean {
  return offset + count < total
}

export function membershipSummary(entry: DirectoryEntry): string {
  if (entry.memberships.length === 0) {
    return "Independent"
  }
  return entry.memberships
    .map((membership) => {
      const name = membership.organization_name ?? membership.organization_id
      return membership.status === "active" ? name : `${name} (${membership.status})`
    })
    .join(", ")
}
