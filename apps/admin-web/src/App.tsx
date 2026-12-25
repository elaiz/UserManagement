import type { ReactNode } from "react"
import { useAuth0 } from "@auth0/auth0-react"
import { Button } from "@/components/ui/button"
import { spaOrigin } from "@/auth0-config"

function isCallbackPath(pathname: string): boolean {
  return pathname === "/callback"
}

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

function App() {
  const { isAuthenticated, isLoading, user, error, loginWithRedirect, logout } =
    useAuth0()
  const onCallback = isCallbackPath(window.location.pathname)
  const callback = callbackQueryState(window.location.search)
  const hasAuthCode = callback.hasCode && callback.hasState
  const invalidCallback =
    onCallback &&
    (Boolean(callback.error) ||
      (!hasAuthCode && !isLoading && !isAuthenticated))

  const signIn = () => {
    void loginWithRedirect({
      appState: { returnTo: "/" },
    })
  }

  const signOut = () => {
    void logout({
      logoutParams: { returnTo: spaOrigin() },
    })
  }

  if (invalidCallback) {
    const message =
      callback.error === "access_denied"
        ? "Sign-in was cancelled. No session was created."
        : "This callback is incomplete or invalid. No session was created."

    return (
      <Shell>
        <p className="max-w-md text-center text-sm">{message}</p>
        <Button type="button" onClick={signIn}>
          Sign in
        </Button>
      </Shell>
    )
  }

  if (onCallback && (isLoading || (hasAuthCode && !isAuthenticated && !error))) {
    return (
      <Shell>
        <p className="text-sm">Completing sign-in…</p>
      </Shell>
    )
  }

  if (onCallback && error) {
    return (
      <Shell>
        <p className="max-w-md text-center text-sm">
          Sign-in could not be completed. No session was created.
        </p>
        <Button type="button" onClick={signIn}>
          Sign in
        </Button>
      </Shell>
    )
  }

  if (isLoading) {
    return (
      <Shell>
        <p className="text-sm">Loading…</p>
      </Shell>
    )
  }

  if (isAuthenticated) {
    return (
      <Shell>
        {user?.email ? (
          <p className="text-sm text-muted-foreground">{user.email}</p>
        ) : (
          <p className="text-sm text-muted-foreground">Signed in</p>
        )}
        <p className="max-w-md text-center text-sm text-muted-foreground">
          Google sign-in proves identity only. Administration is not granted
          from this login.
        </p>
        <Button type="button" variant="outline" onClick={signOut}>
          Sign out
        </Button>
      </Shell>
    )
  }

  return (
    <Shell>
      <Button type="button" onClick={signIn}>
        Sign in
      </Button>
    </Shell>
  )
}

function Shell({ children }: { children: ReactNode }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background px-6">
      <h1 className="text-4xl font-bold tracking-tight">UserManagement</h1>
      {children}
    </main>
  )
}

export default App
