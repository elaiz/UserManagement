import { Navigate } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { Shell } from "@/components/Shell"
import { useSession } from "@/auth/session-context"

export function HomePage() {
  const session = useSession()

  if (session.isLoading) {
    return (
      <Shell>
        <p className="text-sm">Loading…</p>
      </Shell>
    )
  }

  if (!session.isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  if (session.canAdmin) {
    return <Navigate to="/users" replace />
  }

  return (
    <Shell>
      {session.email ? (
        <p className="text-sm text-muted-foreground">{session.email}</p>
      ) : (
        <p className="text-sm text-muted-foreground">Signed in</p>
      )}
      <p className="max-w-md text-center text-sm text-muted-foreground">
        You are signed in. This account does not have organization admin or
        Super Administrator rights, so the user dashboard stays closed.
      </p>
      <Button type="button" variant="outline" onClick={() => session.signOut()}>
        Sign out
      </Button>
    </Shell>
  )
}
