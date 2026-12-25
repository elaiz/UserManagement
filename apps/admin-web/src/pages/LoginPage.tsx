import { Navigate } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { useSession } from "@/auth/session-context"
import { Shell } from "@/components/Shell"

export function LoginPage() {
  const session = useSession()

  if (session.isLoading) {
    return (
      <Shell>
        <p className="text-sm">Loading…</p>
      </Shell>
    )
  }

  if (session.isAuthenticated) {
    return <Navigate to={session.canAdmin ? "/users" : "/"} replace />
  }

  if (session.mode === "dev") {
    return (
      <Shell>
        <p className="max-w-md text-center text-sm text-muted-foreground">
          Local DevAuth fixtures. This path is for local learning only and must
          not be enabled in production.
        </p>
        <div className="flex flex-col gap-2">
          <Button type="button" onClick={() => session.signInDev("admin")}>
            Organization admin
          </Button>
          <Button
            type="button"
            variant="secondary"
            onClick={() => session.signInDev("platform")}
          >
            Platform admin
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={() => session.signInDev("viewer")}
          >
            Viewer
          </Button>
        </div>
        {session.error ? (
          <p className="max-w-md text-center text-sm">{session.error}</p>
        ) : null}
      </Shell>
    )
  }

  return (
    <Shell>
      <p className="max-w-md text-center text-sm text-muted-foreground">
        Sign in with Auth0 Universal Login, including Google. A Google identity
        proves who you are. Administration still depends on organization or
        platform grants.
      </p>
      <Button type="button" onClick={() => session.signIn()}>
        Sign in
      </Button>
    </Shell>
  )
}
