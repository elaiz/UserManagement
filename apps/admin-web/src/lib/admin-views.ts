import { usersListPath, type AdminContext } from "@/lib/admin-context"

export type NavItem = { to: string; label: string }

/** Organizations and All People exist only in a validated platform context. */
export function platformViewsAllowed(ctx: AdminContext): boolean {
  return ctx.kind === "platform"
}

export function navItems(ctx: AdminContext): NavItem[] {
  const items: NavItem[] = [{ to: usersListPath(ctx), label: "Members" }]
  if (platformViewsAllowed(ctx)) {
    items.push({ to: "/organizations", label: "Organizations" })
    items.push({ to: "/people", label: "All People" })
  }
  return items
}

export type ScopeKind = "personal" | "organization" | "platform"

export function scopeLabel(kind: ScopeKind, organizationName?: string | null): string {
  switch (kind) {
    case "personal":
      return "Personal"
    case "organization":
      return organizationName ? `Organization: ${organizationName}` : "Organization"
    case "platform":
      return "Platform"
  }
}

export function personDetailPath(userId: string): string {
  return `/people/${encodeURIComponent(userId)}`
}

export function organizationDetailPath(organizationId: string): string {
  return `/organizations/${encodeURIComponent(organizationId)}`
}
