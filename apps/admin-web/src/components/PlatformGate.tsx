import type { ReactNode } from "react"
import { Navigate } from "react-router-dom"
import { AdminLayout } from "@/components/AdminHeader"
import { Loading } from "@/components/AsyncState"
import { useSession } from "@/auth/session-context"
import { useAdminContext, type AdminContextValue } from "@/auth/use-admin-context"
import { platformViewsAllowed } from "@/lib/admin-views"

/**
 * Platform-only pages. Children mount, and so make platform API calls, only
 * once the server-validated context is `platform`; organization admins are
 * redirected to their member list.
 */
export function PlatformGate({
  wide = false,
  children,
}: {
  wide?: boolean
  children: (admin: AdminContextValue) => ReactNode
}) {
  const session = useSession()
  const admin = useAdminContext()
  const { context } = admin

  if (session.isLoading) {
    return (
      <main className="p-6">
        <Loading />
      </main>
    )
  }

  if (!session.isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  if (!session.canAdmin) {
    return <Navigate to="/" replace />
  }

  if (context.kind === "organization") {
    return <Navigate to="/users" replace />
  }

  return (
    <AdminLayout admin={admin} wide={wide}>
      {context.kind === "loading" ? <Loading>Checking access…</Loading> : null}
      {context.kind === "stale" || context.kind === "denied" || context.kind === "none" ? (
        <p className="text-sm text-muted-foreground">
          This area is available to platform Super Administrators with a valid session.
        </p>
      ) : null}
      {platformViewsAllowed(context) ? children(admin) : null}
    </AdminLayout>
  )
}
