import { createContext, useContext } from "react"
import type { AccessClaims } from "@/auth/claims"
import type { DevAuthFixture } from "@/auth0-config"

export type SessionValue = {
  mode: "auth0" | "dev"
  isLoading: boolean
  isAuthenticated: boolean
  email: string
  claims: AccessClaims
  error: string | null
  canAdmin: boolean
  signIn: (options?: { organization?: string }) => void
  signInDev: (fixture: DevAuthFixture) => void
  signOut: () => void
  switchContext: (organizationId?: string) => void
  getAccessToken: () => Promise<string>
}

export const SessionContext = createContext<SessionValue | null>(null)

export const emptyClaims: AccessClaims = {
  sub: "",
  email: "",
  roles: [],
  permissions: [],
  apps: [],
  orgId: "",
}

export function useSession(): SessionValue {
  const value = useContext(SessionContext)
  if (!value) {
    throw new Error("SessionProvider is missing")
  }
  return value
}
