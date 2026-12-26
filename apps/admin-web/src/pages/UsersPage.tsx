import { useEffect, useState, type FormEvent } from "react"
import { Link, Navigate } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { OrgContextChip } from "@/components/OrgContextChip"
import { useSession } from "@/auth/session-context"
import { useAdminContext } from "@/auth/use-admin-context"
import { activeOrganizationId, userDetailPath } from "@/lib/admin-context"
import {
  ApiError,
  inviteOrganizationUser,
  invitePlatformUser,
  listOrganizationUsers,
  listPlatformUsers,
  type AdminUser,
} from "@/api/client"

type UsersResult = {
  key: string
  users: AdminUser[]
  error: string | null
}

function describeError(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    return `${err.status}: ${err.message}`
  }
  return err instanceof Error ? err.message : fallback
}

export function UsersPage() {
  const session = useSession()
  const admin = useAdminContext()
  const [result, setResult] = useState<UsersResult | null>(null)
  const [reloadNonce, setReloadNonce] = useState(0)
  const [inviteError, setInviteError] = useState<string | null>(null)
  const [orgDraft, setOrgDraft] = useState("")
  const [inviteEmail, setInviteEmail] = useState("")
  const [inviteOrg, setInviteOrg] = useState("")

  const { context } = admin
  const platformAdmin = context.kind === "platform"
  const validContext = context.kind === "organization" || platformAdmin
  const activeOrg = activeOrganizationId(context)
  const getAccessToken = session.getAccessToken
  const fetchKey = activeOrg ? `${admin.contextKey}#${reloadNonce}` : ""
  const loading = Boolean(fetchKey) && result?.key !== fetchKey
  const current = result && result.key === fetchKey ? result : null
  const users = current?.users ?? []

  useEffect(() => {
    if (!fetchKey || !activeOrg) {
      return
    }
    let cancelled = false
    void getAccessToken()
      .then((token) =>
        platformAdmin ? listPlatformUsers(token, activeOrg) : listOrganizationUsers(token),
      )
      .then((next) => {
        if (!cancelled) {
          setResult({ key: fetchKey, users: next, error: null })
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setResult({ key: fetchKey, users: [], error: describeError(err, "Could not load users") })
        }
      })
    return () => {
      cancelled = true
    }
  }, [activeOrg, fetchKey, getAccessToken, platformAdmin])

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
    setInviteError(null)
    try {
      const token = await getAccessToken()
      if (platformAdmin) {
        await invitePlatformUser(token, {
          email: inviteEmail,
          organization_id: inviteOrg.trim() || null,
          roles: ["viewer"],
          apps: ["usm"],
        })
      } else if (context.kind === "organization") {
        await inviteOrganizationUser(token, {
          email: inviteEmail,
          organization_id: context.organizationId,
          roles: ["viewer"],
          apps: ["usm"],
        })
      } else {
        return
      }
      setInviteEmail("")
      setReloadNonce((value) => value + 1)
    } catch (err) {
      setInviteError(describeError(err, "Invite failed"))
    }
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-5xl flex-col gap-6 bg-background px-6 py-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-2">
          <h1 className="text-3xl font-bold tracking-tight">UserManagement</h1>
          <p className="text-sm text-muted-foreground">
            {session.email || session.claims.sub || "Signed in"}
          </p>
          <OrgContextChip context={context} onSelectOrg={admin.setOrg} />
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
              setResult(null)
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
                setResult(null)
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
          <p className="mt-3 text-sm text-muted-foreground">
            Platform lists show one organization at a time. Choose the active
            organization above; the Super Administrator token is unchanged.
          </p>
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
                placeholder={activeOrg || "org_local"}
              />
            </label>
          ) : null}
          <Button type="submit" disabled={!validContext}>
            Invite viewer
          </Button>
        </form>
        {inviteError ? <p className="mt-2 text-sm text-destructive">{inviteError}</p> : null}
      </section>

      <section className="rounded-md border p-4">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">Users</h2>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={!activeOrg}
            onClick={() => setReloadNonce((value) => value + 1)}
          >
            Refresh
          </Button>
        </div>
        {!activeOrg ? (
          <p className="text-sm text-muted-foreground">
            {platformAdmin
              ? "Select an organization to list its members."
              : "No active organization. Users are not listed."}
          </p>
        ) : null}
        {loading ? <p className="text-sm">Loading users…</p> : null}
        {current?.error ? <p className="text-sm text-destructive">{current.error}</p> : null}
        {current && !current.error && users.length === 0 ? (
          <p className="text-sm text-muted-foreground">No users in this organization.</p>
        ) : null}
        {activeOrg && users.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b">
                  <th className="py-2 pr-3 font-medium">Email</th>
                  <th className="py-2 pr-3 font-medium">Organization</th>
                  <th className="py-2 pr-3 font-medium">Roles</th>
                  <th className="py-2 pr-3 font-medium">Apps</th>
                  <th className="py-2 pr-3 font-medium">Status</th>
                  <th className="py-2 font-medium">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {users.map((user) => (
                  <tr key={`${user.id}-${user.organization_id ?? "personal"}`} className="border-b">
                    <td className="py-2 pr-3">{user.email}</td>
                    <td className="py-2 pr-3">{user.organization_id ?? "independent"}</td>
                    <td className="py-2 pr-3">{user.roles.join(", ") || "—"}</td>
                    <td className="py-2 pr-3">{user.apps.join(", ") || "—"}</td>
                    <td className="py-2 pr-3">{user.status}</td>
                    <td className="py-2">
                      <Button asChild variant="outline" size="sm">
                        <Link to={userDetailPath(user.id, activeOrg)}>Open</Link>
                      </Button>
                    </td>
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
