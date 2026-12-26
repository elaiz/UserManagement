import { useCallback, useEffect, useState } from "react"
import { useSearchParams } from "react-router-dom"
import { useSession } from "@/auth/session-context"
import { ApiError, getSession, type AdminSession } from "@/api/client"
import {
  contextKey,
  resolveAdminContext,
  type AdminContext,
  type SessionFailure,
} from "@/lib/admin-context"

type LoadedSession = {
  key: string
  session: AdminSession | null
  error: SessionFailure | null
}

function toFailure(err: unknown): SessionFailure {
  if (err instanceof ApiError) {
    return { status: err.status, message: err.message }
  }
  return {
    status: 0,
    message: err instanceof Error ? err.message : "Could not verify the session",
  }
}

export type AdminContextValue = {
  context: AdminContext
  contextKey: string
  permissions: string[]
  canAssignRoles: boolean
  urlOrg: string | null
  setOrg: (organizationId: string | null) => void
  refresh: () => void
}

export function useAdminContext(): AdminContextValue {
  const session = useSession()
  const [searchParams, setSearchParams] = useSearchParams()
  const [loaded, setLoaded] = useState<LoadedSession | null>(null)
  const [nonce, setNonce] = useState(0)

  const urlOrg = searchParams.get("org")
  const getAccessToken = session.getAccessToken
  const enabled = !session.isLoading && session.isAuthenticated && session.canAdmin
  const fetchKey = enabled
    ? `${session.mode}:${session.claims.sub}:${session.claims.orgId}#${nonce}`
    : ""

  useEffect(() => {
    if (!fetchKey) {
      return
    }
    let cancelled = false
    void getAccessToken()
      .then((token) => getSession(token))
      .then((value) => {
        if (!cancelled) {
          setLoaded({ key: fetchKey, session: value, error: null })
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setLoaded({ key: fetchKey, session: null, error: toFailure(err) })
        }
      })
    return () => {
      cancelled = true
    }
  }, [fetchKey, getAccessToken])

  const current = loaded && loaded.key === fetchKey ? loaded : null
  const context = resolveAdminContext({
    claims: session.claims,
    sessionOrgId: current ? (current.session?.org_id ?? null) : undefined,
    sessionError: current?.error ?? null,
    urlOrg,
  })
  const permissions = current?.session?.permissions ?? []
  const validContext = context.kind === "organization" || context.kind === "platform"

  const setOrg = useCallback(
    (organizationId: string | null) => {
      setSearchParams((previous) => {
        const next = new URLSearchParams(previous)
        if (organizationId) {
          next.set("org", organizationId)
        } else {
          next.delete("org")
        }
        return next
      })
    },
    [setSearchParams],
  )

  const refresh = useCallback(() => setNonce((value) => value + 1), [])

  return {
    context,
    contextKey: contextKey(context),
    permissions,
    canAssignRoles: validContext && permissions.includes("admin:roles"),
    urlOrg,
    setOrg,
    refresh,
  }
}
