import type { ReactNode } from "react"
import { NavLink } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { OrgContextChip } from "@/components/OrgContextChip"
import { useSession } from "@/auth/session-context"
import type { AdminContextValue } from "@/auth/use-admin-context"
import { navItems } from "@/lib/admin-views"
import { cn } from "@/lib/utils"

export function AdminHeader({
  admin,
  onSelectOrg,
  actions,
}: {
  admin: AdminContextValue
  /** When set, platform admins can choose the active organization. */
  onSelectOrg?: (organizationId: string | null) => void
  actions?: ReactNode
}) {
  const session = useSession()
  return (
    <header className="flex flex-col gap-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-2">
          <h1 className="text-3xl font-bold tracking-tight">UserManagement</h1>
          <p className="text-sm text-muted-foreground">
            {session.email || session.claims.sub || "Signed in"}
          </p>
          <OrgContextChip context={admin.context} onSelectOrg={onSelectOrg} />
        </div>
        <div className="flex flex-wrap gap-2">
          {actions}
          <Button type="button" variant="outline" onClick={() => session.signOut()}>
            Sign out
          </Button>
        </div>
      </div>
      <nav aria-label="Admin sections">
        <ul className="flex flex-wrap gap-1 border-b">
          {navItems(admin.context).map((item) => (
            <li key={item.label}>
              <NavLink
                to={item.to}
                className={({ isActive }) =>
                  cn(
                    "-mb-px inline-block border-b-2 px-3 py-2 text-sm font-medium outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    isActive
                      ? "border-primary text-foreground"
                      : "border-transparent text-muted-foreground hover:text-foreground",
                  )
                }
              >
                {item.label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
    </header>
  )
}

export function AdminLayout({
  admin,
  onSelectOrg,
  actions,
  wide = false,
  children,
}: {
  admin: AdminContextValue
  onSelectOrg?: (organizationId: string | null) => void
  actions?: ReactNode
  wide?: boolean
  children: ReactNode
}) {
  return (
    <main
      className={cn(
        "mx-auto flex min-h-screen w-full flex-col gap-6 bg-background px-6 py-8",
        wide ? "max-w-5xl" : "max-w-3xl",
      )}
    >
      <AdminHeader admin={admin} onSelectOrg={onSelectOrg} actions={actions} />
      {children}
    </main>
  )
}
