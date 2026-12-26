import { useEffect, useState, type FormEvent } from "react"
import { Link, Navigate, useParams } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { OrgContextChip } from "@/components/OrgContextChip"
import { useSession } from "@/auth/session-context"
import { useAdminContext } from "@/auth/use-admin-context"
import {
  activeOrganizationId,
  detailScopeAllowed,
  usersListPath,
} from "@/lib/admin-context"
import {
  primaryRole,
  roleEditPolicy,
  roleLabel,
  rolesChanged,
  ROLE_OPTIONS,
  type AssignableRole,
  type RoleEditPolicy,
} from "@/lib/roles"
import {
  ApiError,
  listOrganizationUsers,
  listPlatformUsers,
  replaceOrganizationUserRoles,
  replacePlatformUserRoles,
  type AdminUser,
} from "@/api/client"

type RowResult = {
  key: string
  user: AdminUser | null
  error: string | null
}

type Notice =
  | { kind: "saved"; message: string }
  | { kind: "expired" }
  | { kind: "forbidden" }
  | { kind: "missing"; organizationId: string }
  | { kind: "error"; message: string }

function RoleEditor({
  user,
  policy,
  onSave,
}: {
  user: AdminUser
  policy: RoleEditPolicy
  onSave: (roles: AssignableRole[]) => Promise<void>
}) {
  const [pending, setPending] = useState<AssignableRole | null>(null)
  const [saving, setSaving] = useState(false)
  const current = primaryRole(user.roles)

  if (!policy.editable) {
    return (
      <div className="flex flex-col gap-1 text-sm">
        <p>
          <span className="font-medium">Role:</span> {roleLabel(current)}
        </p>
        {policy.reason ? <p className="text-muted-foreground">{policy.reason}</p> : null}
      </div>
    )
  }

  const selected = pending ?? current ?? ""
  const changed = pending !== null && rolesChanged(user.roles, [pending])
  const options = ROLE_OPTIONS.filter((option) => policy.options.includes(option.value))

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (!pending || !changed) {
      return
    }
    setSaving(true)
    try {
      await onSave([pending])
    } finally {
      setPending(null)
      setSaving(false)
    }
  }

  return (
    <form className="flex flex-wrap items-end gap-2" onSubmit={onSubmit}>
      <label className="flex min-w-48 flex-col gap-1 text-sm">
        Role
        <select
          className="h-9 rounded-md border bg-background px-3"
          value={selected}
          disabled={saving}
          onChange={(event) => setPending(event.target.value as AssignableRole)}
        >
          {selected === "" ? (
            <option value="" disabled>
              Select a role
            </option>
          ) : null}
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
      <Button type="submit" disabled={!changed || saving}>
        {saving ? "Saving…" : "Save"}
      </Button>
    </form>
  )
}

export function UserDetailPage() {
  const session = useSession()
  const admin = useAdminContext()
  const params = useParams()
  const [rowResult, setRowResult] = useState<RowResult | null>(null)
  const [reloadNonce, setReloadNonce] = useState(0)
  const [notice, setNotice] = useState<Notice | null>(null)

  const userId = params.id ?? ""
  const { context } = admin
  const platformAdmin = context.kind === "platform"
  const activeOrg = activeOrganizationId(context)
  const scopeAllowed = detailScopeAllowed(context, admin.urlOrg)
  const getAccessToken = session.getAccessToken
  const fetchKey = scopeAllowed && userId ? `${admin.contextKey}:${userId}#${reloadNonce}` : ""
  const current = rowResult && rowResult.key === fetchKey ? rowResult : null
  const loading = Boolean(fetchKey) && !current
  const backPath = usersListPath(context)

  useEffect(() => {
    if (!fetchKey || !activeOrg) {
      return
    }
    let cancelled = false
    void getAccessToken()
      .then((token) =>
        platformAdmin ? listPlatformUsers(token, activeOrg) : listOrganizationUsers(token),
      )
      .then((users) => {
        if (!cancelled) {
          const user = users.find((item) => item.id === userId) ?? null
          setRowResult({ key: fetchKey, user, error: null })
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          const message =
            err instanceof ApiError
              ? `${err.status}: ${err.message}`
              : err instanceof Error
                ? err.message
                : "Could not load this membership"
          setRowResult({ key: fetchKey, user: null, error: message })
        }
      })
    return () => {
      cancelled = true
    }
  }, [activeOrg, fetchKey, getAccessToken, platformAdmin, userId])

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

  const saveRoles = async (roles: AssignableRole[]) => {
    if (!scopeAllowed || !activeOrg) {
      return
    }
    setNotice(null)
    try {
      const token = await getAccessToken()
      const updated = platformAdmin
        ? await replacePlatformUserRoles(token, userId, activeOrg, roles)
        : await replaceOrganizationUserRoles(token, userId, roles)
      setRowResult({ key: fetchKey, user: updated, error: null })
      setNotice({
        kind: "saved",
        message: `Role saved as ${roleLabel(primaryRole(updated.roles))}.`,
      })
    } catch (err) {
      if (!(err instanceof ApiError)) {
        setNotice({
          kind: "error",
          message: err instanceof Error ? err.message : "Could not save the role",
        })
        return
      }
      if (err.status === 401) {
        setNotice({ kind: "expired" })
      } else if (err.status === 403) {
        setNotice({ kind: "forbidden" })
        setReloadNonce((value) => value + 1)
        admin.refresh()
      } else if (err.status === 404) {
        setNotice({ kind: "missing", organizationId: activeOrg })
      } else if (err.status === 409 || err.status === 422) {
        setNotice({ kind: "error", message: err.message })
      } else {
        setNotice({ kind: "error", message: `${err.status}: ${err.message}` })
      }
    }
  }

  const user = current?.user ?? null
  const policy = user
    ? roleEditPolicy({
        actor: platformAdmin ? "platform" : "organization",
        permissions: admin.permissions,
        currentRoles: user.roles,
      })
    : null

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col gap-6 bg-background px-6 py-8">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-2">
          <h1 className="text-3xl font-bold tracking-tight">UserManagement</h1>
          <p className="text-sm text-muted-foreground">
            {session.email || session.claims.sub || "Signed in"}
          </p>
          <OrgContextChip context={context} />
        </div>
        <Button asChild variant="outline">
          <Link to={backPath}>Back to users</Link>
        </Button>
      </header>

      {notice ? (
        <section role="status" className="rounded-md border p-3 text-sm">
          {notice.kind === "saved" ? <p>{notice.message}</p> : null}
          {notice.kind === "expired" ? (
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-destructive">Your session expired.</p>
              <Button type="button" size="sm" onClick={() => session.signIn()}>
                Sign in
              </Button>
            </div>
          ) : null}
          {notice.kind === "forbidden" ? (
            <p className="text-destructive">
              You are not allowed to change this role in this context.
            </p>
          ) : null}
          {notice.kind === "missing" ? (
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-destructive">
                This membership is no longer in {notice.organizationId}.
              </p>
              <Button asChild size="sm" variant="outline">
                <Link to={backPath}>Back to users</Link>
              </Button>
            </div>
          ) : null}
          {notice.kind === "error" ? <p className="text-destructive">{notice.message}</p> : null}
        </section>
      ) : null}

      <section className="rounded-md border p-4">
        <h2 className="mb-3 text-lg font-semibold">Membership</h2>
        {context.kind === "loading" ? (
          <p className="text-sm">Checking organization context…</p>
        ) : null}
        {context.kind === "stale" || context.kind === "denied" || context.kind === "none" ? (
          <p className="text-sm text-muted-foreground">
            Editing is disabled until the organization context is valid.
          </p>
        ) : null}
        {(context.kind === "organization" || context.kind === "platform") && !scopeAllowed ? (
          <p className="text-sm text-destructive">
            This membership is outside your active organization.
          </p>
        ) : null}
        {loading ? <p className="text-sm">Loading membership…</p> : null}
        {current?.error ? <p className="text-sm text-destructive">{current.error}</p> : null}
        {current && !current.error && !user ? (
          <p className="text-sm text-muted-foreground">
            This user has no membership in {activeOrg}.
          </p>
        ) : null}
        {user && policy ? (
          <div className="flex flex-col gap-4">
            <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
              <dt className="font-medium">Email</dt>
              <dd>{user.email}</dd>
              <dt className="font-medium">Organization</dt>
              <dd>{user.organization_id ?? activeOrg}</dd>
              <dt className="font-medium">Status</dt>
              <dd>{user.status}</dd>
              <dt className="font-medium">Current role</dt>
              <dd>{roleLabel(primaryRole(user.roles))}</dd>
            </dl>
            <RoleEditor
              key={`${admin.contextKey}:${userId}`}
              user={user}
              policy={policy}
              onSave={saveRoles}
            />
          </div>
        ) : null}
      </section>
    </main>
  )
}
