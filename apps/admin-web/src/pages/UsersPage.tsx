import { useCallback, useEffect, useState, type FormEvent } from "react"
import { Navigate } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { useSession } from "@/auth/session-context"
import { isOrganizationAdmin, isPlatformAdmin } from "@/auth/claims"
import {
  ApiError,
  inviteOrganizationUser,
  invitePlatformUser,
  listOrganizationUsers,
  listPlatformUsers,
  type AdminUser,
} from "@/api/client"

export function UsersPage() {
  const session = useSession()
  const [users, setUsers] = useState<AdminUser[]>([])
  const [completedFetchKey, setCompletedFetchKey] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [orgDraft, setOrgDraft] = useState("")
  const [platformOrgFilter, setPlatformOrgFilter] = useState("")
  const [inviteEmail, setInviteEmail] = useState("")
  const [inviteOrg, setInviteOrg] = useState("")

  const orgAdmin = isOrganizationAdmin(session.claims)
  const platformAdmin = isPlatformAdmin(session.claims)
  const contextLabel = platformAdmin
    ? "Platform Super Administrator"
    : session.claims.orgId
      ? `Organization ${session.claims.orgId}`
      : "No organization"

  const getAccessToken = session.getAccessToken
  const fetchKey = `${platformAdmin ? "p" : orgAdmin ? "o" : "n"}:${platformOrgFilter}`
  const loading = completedFetchKey !== fetchKey

  const fetchUsers = useCallback(async () => {
    const token = await getAccessToken()
    if (platformAdmin) {
      return listPlatformUsers(token, platformOrgFilter || undefined)
    }
    if (orgAdmin) {
      return listOrganizationUsers(token)
    }
    return []
  }, [getAccessToken, orgAdmin, platformAdmin, platformOrgFilter])

  const loadUsers = useCallback(async () => {
    setCompletedFetchKey(null)
    setError(null)
    try {
      setUsers(await fetchUsers())
    } catch (err) {
      const message =
        err instanceof ApiError
          ? `${err.status}: ${err.message}`
          : err instanceof Error
            ? err.message
            : "Could not load users"
      setError(message)
      setUsers([])
    } finally {
      setCompletedFetchKey(fetchKey)
    }
  }, [fetchKey, fetchUsers])

  useEffect(() => {
    if (session.isLoading || !session.isAuthenticated || !session.canAdmin) {
      return
    }
    let cancelled = false
    void fetchUsers()
      .then((next) => {
        if (!cancelled) {
          setUsers(next)
          setError(null)
        }
      })
      .catch((err: unknown) => {
        if (cancelled) {
          return
        }
        const message =
          err instanceof ApiError
            ? `${err.status}: ${err.message}`
            : err instanceof Error
              ? err.message
              : "Could not load users"
        setError(message)
        setUsers([])
      })
      .finally(() => {
        if (!cancelled) {
          setCompletedFetchKey(fetchKey)
        }
      })
    return () => {
      cancelled = true
    }
  }, [
    fetchKey,
    fetchUsers,
    session.canAdmin,
    session.isAuthenticated,
    session.isLoading,
  ])

  if (session.isLoading) {
    return (
      <main className="p-6">
        <p className="text-sm">Loading…</p>
      </main>
    )
  }

  if (!session.isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  if (!session.canAdmin) {
    return <Navigate to="/" replace />
  }

  const onInvite = async (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    try {
      const token = await getAccessToken()
      if (platformAdmin) {
        await invitePlatformUser(token, {
          email: inviteEmail,
          organization_id: inviteOrg.trim() || null,
          roles: ["viewer"],
          apps: ["usm"],
        })
      } else {
        await inviteOrganizationUser(token, {
          email: inviteEmail,
          organization_id: session.claims.orgId,
          roles: ["viewer"],
          apps: ["usm"],
        })
      }
      setInviteEmail("")
      await loadUsers()
    } catch (err) {
      const message =
        err instanceof ApiError
          ? `${err.status}: ${err.message}`
          : err instanceof Error
            ? err.message
            : "Invite failed"
      setError(message)
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-5xl flex-col gap-6 bg-background px-6 py-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">UserManagement</h1>
          <p className="text-sm text-muted-foreground">
            {session.email || session.claims.sub || "Signed in"}
          </p>
          <p className="text-sm text-muted-foreground">{contextLabel}</p>
        </div>
        <Button type="button" variant="outline" onClick={() => session.signOut()}>
          Sign out
        </Button>
      </header>

      <section className="rounded-md border p-4">
        <h2 className="mb-2 text-lg font-semibold">Organization context</h2>
        {session.mode === "auth0" ? (
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(event) => {
              event.preventDefault()
              setUsers([])
              session.switchContext(orgDraft)
            }}
          >
            <label className="flex min-w-64 flex-1 flex-col gap-1 text-sm">
              Auth0 organization id
              <input
                className="h-9 rounded-md border bg-background px-3"
                value={orgDraft}
                onChange={(event) => setOrgDraft(event.target.value)}
                placeholder={session.claims.orgId || "org_…"}
              />
            </label>
            <Button type="submit">Switch organization</Button>
            <Button
              type="button"
              variant="secondary"
              onClick={() => {
                setUsers([])
                session.switchContext()
              }}
            >
              Personal or platform
            </Button>
          </form>
        ) : (
          <p className="text-sm text-muted-foreground">
            DevAuth fixtures keep a fixed context. Sign out and choose another
            fixture to change organization or platform access.
          </p>
        )}
        {platformAdmin ? (
          <form
            className="mt-3 flex flex-wrap items-end gap-2"
            onSubmit={(event) => {
              event.preventDefault()
              setPlatformOrgFilter(orgDraft.trim())
              setUsers([])
            }}
          >
            <p className="w-full text-sm text-muted-foreground">
              Platform lists can filter by organization without changing the
              Super Administrator token.
            </p>
            <Button type="submit" variant="outline">
              Filter users by organization id
            </Button>
            <Button
              type="button"
              variant="ghost"
              onClick={() => {
                setPlatformOrgFilter("")
                setUsers([])
              }}
            >
              Show all users
            </Button>
          </form>
        ) : null}
      </section>

      <section className="rounded-md border p-4">
        <h2 className="mb-2 text-lg font-semibold">Invite user</h2>
        <form className="flex flex-wrap items-end gap-2" onSubmit={onInvite}>
          <label className="flex min-w-64 flex-1 flex-col gap-1 text-sm">
            Email
            <input
              className="h-9 rounded-md border bg-background px-3"
              type="email"
              required
              value={inviteEmail}
              onChange={(event) => setInviteEmail(event.target.value)}
            />
          </label>
          {platformAdmin ? (
            <label className="flex min-w-48 flex-col gap-1 text-sm">
              Organization id (blank for independent)
              <input
                className="h-9 rounded-md border bg-background px-3"
                value={inviteOrg}
                onChange={(event) => setInviteOrg(event.target.value)}
                placeholder="org_local"
              />
            </label>
          ) : null}
          <Button type="submit">Invite viewer</Button>
        </form>
      </section>

      <section className="rounded-md border p-4">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Users</h2>
          <Button type="button" variant="outline" size="sm" onClick={() => void loadUsers()}>
            Refresh
          </Button>
        </div>
        {loading ? <p className="text-sm">Loading users…</p> : null}
        {error ? <p className="text-sm text-destructive">{error}</p> : null}
        {!loading && !error && users.length === 0 ? (
          <p className="text-sm text-muted-foreground">No users in this context.</p>
        ) : null}
        {users.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b">
                  <th className="py-2 pr-3 font-medium">Email</th>
                  <th className="py-2 pr-3 font-medium">Organization</th>
                  <th className="py-2 pr-3 font-medium">Roles</th>
                  <th className="py-2 pr-3 font-medium">Apps</th>
                  <th className="py-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <tr key={`${user.id}-${user.organization_id ?? "personal"}`} className="border-b">
                    <td className="py-2 pr-3">{user.email}</td>
                    <td className="py-2 pr-3">{user.organization_id ?? "independent"}</td>
                    <td className="py-2 pr-3">{user.roles.join(", ") || "—"}</td>
                    <td className="py-2 pr-3">{user.apps.join(", ") || "—"}</td>
                    <td className="py-2">{user.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>
    </main>
  )
}
