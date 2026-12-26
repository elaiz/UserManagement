import { Navigate } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { Shell } from "@/components/Shell"
import { useSession } from "@/auth/session-context"

function callbackQueryState(search: string): {
  error: string | null
  hasCode: boolean
  hasState: boolean
} {
  const params = new URLSearchParams(search)
  return {
    error: params.get("error"),
    hasCode: params.has("code") && Boolean(params.get("code")),
    hasState: params.has("state") && Boolean(params.get("state")),
  }
}

export function CallbackPage() {
  const session = useSession()
  const callback = callbackQueryState(window.location.search)
  const hasAuthCode = callback.hasCode && callback.hasState
  const invalidCallback =
    Boolean(callback.error) ||
    (!hasAuthCode && !session.isLoading && !session.isAuthenticated)

  if (session.mode === "dev") {
    return (
      <Shell>
        <p className="max-w-md text-center text-sm">
          DevAuth does not use the Auth0 callback. No session was created.
        </p>
        <Button type="button" onClick={() => session.signIn()}>
          Sign in
        </Button>
      </Shell>
    )
  }

  if (invalidCallback) {
    const message =
      callback.error === "access_denied"
        ? "Sign-in was cancelled. No session was created."
        : "This callback is incomplete or invalid. No session was created."
    return (
      <Shell>
        <p className="max-w-md text-center text-sm">{message}</p>
        <Button type="button" onClick={() => session.signIn()}>
          Sign in
        </Button>
      </Shell>
    )
  }

  if (session.error) {
    return (
      <Shell>
        <p className="max-w-md text-center text-sm">
          Sign-in could not be completed. No session was created.
        </p>
        <Button type="button" onClick={() => session.signIn()}>
          Sign in
        </Button>
      </Shell>
    )
  }

  if (session.isLoading || (hasAuthCode && !session.isAuthenticated)) {
    return (
      <Shell>
        <p className="text-sm">Completing sign-in…</p>
      </Shell>
    )
  }

  if (session.isAuthenticated && !session.isLoading && !hasAuthCode) {
    return <Navigate to={session.canAdmin ? "/users" : "/"} replace />
  }

  return (
    <Shell>
      <p className="text-sm">Completing sign-in…</p>
    </Shell>
  )
}
