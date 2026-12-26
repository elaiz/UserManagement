import { useCallback, useMemo, useState, type ReactNode } from "react"
import { useAuth0 } from "@auth0/auth0-react"
import { canOpenAdminDashboard, claimsFromRecord, decodeJwtPayload } from "@/auth/claims"
import {
  emptyClaims,
  SessionContext,
  type SessionValue,
} from "@/auth/session-context"
import {
  readDevAuthToken,
  spaOrigin,
  type DevAuthFixture,
} from "@/auth0-config"

const DEV_SESSION_KEY = "usm.dev.session"

function readDevSessionToken(): string {
  try {
    return (sessionStorage.getItem(DEV_SESSION_KEY) ?? "").trim()
  } catch {
    return ""
  }
}

function writeDevSessionToken(token: string): void {
  sessionStorage.setItem(DEV_SESSION_KEY, token)
}

function clearDevSessionToken(): void {
  sessionStorage.removeItem(DEV_SESSION_KEY)
}

export function DevAuthSessionProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState(readDevSessionToken)
  const [error, setError] = useState<string | null>(null)

  const claims = useMemo(() => {
    if (!token) {
      return emptyClaims
    }
    try {
      return claimsFromRecord(decodeJwtPayload(token))
    } catch {
      return emptyClaims
    }
  }, [token])

  const signInDev = useCallback((fixture: DevAuthFixture) => {
    const next = readDevAuthToken(fixture)
    if (!next) {
      setError(
        "DevAuth fixture tokens are missing. Copy .env.example to .env and restart Vite.",
      )
      return
    }
    writeDevSessionToken(next)
    setToken(next)
    setError(null)
  }, [])

  const signOut = useCallback(() => {
    clearDevSessionToken()
    setToken("")
    window.location.assign("/login")
  }, [])

  const getAccessToken = useCallback(async () => {
    if (!token) {
      throw new Error("Not signed in")
    }
    return token
  }, [token])

  const value = useMemo<SessionValue>(
    () => ({
      mode: "dev",
      isLoading: false,
      isAuthenticated: Boolean(token) && Boolean(claims.sub),
      email: claims.email,
      claims,
      error,
      canAdmin: canOpenAdminDashboard(claims),
      signIn: () => {
        window.location.assign("/login")
      },
      signInDev,
      signOut,
      switchContext: () => {
        window.location.assign("/login")
      },
      getAccessToken,
    }),
    [claims, error, getAccessToken, signInDev, signOut, token],
  )

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}

export function Auth0SessionProvider({ children }: { children: ReactNode }) {
  const {
    isAuthenticated,
    isLoading,
    user,
    error,
    loginWithRedirect,
    logout,
    getAccessTokenSilently,
  } = useAuth0()

  const claims = useMemo(() => {
    if (!isAuthenticated) {
      return emptyClaims
    }
    // Auth0 `user` is the decoded ID token, including namespaced Elaiz claims.
    const mapped = claimsFromRecord((user ?? {}) as Record<string, unknown>)
    return {
      ...mapped,
      email: user?.email || mapped.email,
    }
  }, [isAuthenticated, user])

  const signIn = useCallback(
    (options?: { organization?: string }) => {
      const organization = options?.organization?.trim()
      void loginWithRedirect({
        appState: { returnTo: "/users" },
        authorizationParams: organization ? { organization } : {},
      })
    },
    [loginWithRedirect],
  )

  const signOut = useCallback(() => {
    void logout({
      logoutParams: { returnTo: spaOrigin() },
    })
  }, [logout])

  const switchContext = useCallback(
    (organizationId?: string) => {
      const organization = organizationId?.trim()
      void loginWithRedirect({
        appState: { returnTo: "/users" },
        authorizationParams: organization ? { organization } : {},
      })
    },
    [loginWithRedirect],
  )

  const getAccessToken = useCallback(async () => {
    // Request the API access token. Google identity tokens are never sent
    // to user-admin-service.
    const token = await getAccessTokenSilently()
    if (!token) {
      throw new Error("Auth0 did not return an access token")
    }
    return token
  }, [getAccessTokenSilently])

  const value = useMemo<SessionValue>(
    () => ({
      mode: "auth0",
      isLoading,
      isAuthenticated,
      email: user?.email || claims.email,
      claims,
      error: error?.message ?? null,
      canAdmin: canOpenAdminDashboard(claims),
      signIn,
      signInDev: () => {
        signIn()
      },
      signOut,
      switchContext,
      getAccessToken,
    }),
    [
      claims,
      error,
      getAccessToken,
      isAuthenticated,
      isLoading,
      signIn,
      signOut,
      switchContext,
      user?.email,
    ],
  )

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}
