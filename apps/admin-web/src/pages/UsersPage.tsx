import { useState, type FormEvent } from "react"
import { Link, Navigate } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { AdminLayout } from "@/components/AdminHeader"
import { EmptyState, ErrorState, Loading } from "@/components/AsyncState"
import { NoticeBanner } from "@/components/NoticeBanner"
import { ScopeBadge, StatusBadge } from "@/components/ScopeBadge"
import { useSession } from "@/auth/session-context"
import { useAdminContext } from "@/auth/use-admin-context"
import { useApiResource } from "@/hooks/use-api-resource"
import { activeOrganizationId, userDetailPath } from "@/lib/admin-context"
import { organizationDetailPath, scopeLabel } from "@/lib/admin-views"
import { describeError, isForbidden, noticeFromError, type Notice } from "@/lib/api-errors"
import { appsLabel } from "@/lib/apps"
import {
  inviteOrganizationUser,
  invitePlatformUser,
  listOrganizationUsers,
  listPlatformUsers,
} from "@/api/client"

export function UsersPage() {
  const session = useSession()
  const admin = useAdminContext()
  const [notice, setNotice] = useState<Notice | null>(null)
  const [orgDraft, setOrgDraft] = useState("")
  const [inviteEmail, setInviteEmail] = useState("")

  const { context } = admin
  const platformAdmin = context.kind === "platform"
  const activeOrg = activeOrganizationId(context)
  const users = useApiResource(activeOrg ? `${admin.contextKey}:users` : "", (token) =>
    platformAdmin && activeOrg ? listPlatformUsers(token, activeOrg) : listOrganizationUsers(token),
  )
  const rows = users.data ?? []

  if (session.isLoading) {
    return (
      <main className="p-6">
        <Loading />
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
    if (!activeOrg) {
      return
    }
    setNotice(null)
    try {
      const token = await session.getAccessToken()
      const body = { email: inviteEmail, organization_id: activeOrg, roles: ["viewer"], apps: ["usm"] }
      if (platformAdmin) {
        await invitePlatformUser(token, body)
      } else {
        await inviteOrganizationUser(token, body)
      }
      setInviteEmail("")
      setNotice({ kind: "saved", message: `Invited ${body.email} as viewer.` })
    } catch (err) {
      setNotice(noticeFromError(err, scopeLabel("organization", activeOrg)))
      if (isForbidden(err)) {
        admin.refresh()
      }
    }
    users.reload()
  }

  return (
    <AdminLayout admin={admin} wide onSelectOrg={platformAdmin ? admin.setOrg : undefined}>
      <section className="rounded-md border p-4">
        <h2 className="mb-2 text-lg font-semibold">Organization context</h2>
        {session.mode === "auth0" ? (
          <form
            className="flex flex-wrap items-end gap-2"
            onSubmit={(event) => {
              event.preventDefault()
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
            <Button type="button" variant="secondary" onClick={() => session.switchContext()}>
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
          <div className="mt-3 flex flex-col gap-2 text-sm text-muted-foreground">
            <p>
              Members are listed one organization at a time. Choose the active
              organization above; the Super Administrator token is unchanged.
              Independent users and cross-organization search are in All People.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button asChild size="sm" variant="outline">
                <Link to="/people">All People</Link>
              </Button>
              {activeOrg ? (
                <Button asChild size="sm" variant="outline">
                  <Link to={organizationDetailPath(activeOrg)}>Organization settings</Link>
                </Button>
              ) : null}
            </div>
          </div>
        ) : null}
      </section>

      <NoticeBanner notice={notice} />

      <section className="rounded-md border p-4" aria-labelledby="invite-heading">
        <div className="mb-2 flex items-center gap-2">
          <h2 id="invite-heading" className="text-lg font-semibold">
            Invite member
          </h2>
          <ScopeBadge kind="organization" />
        </div>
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
          <Button type="submit" disabled={!activeOrg}>
            Invite viewer
          </Button>
        </form>
        <p className="mt-2 text-sm text-muted-foreground">
          {activeOrg
            ? `The invite is created in ${activeOrg} with UserManagement access.`
            : "Select an active organization to invite members."}
        </p>
      </section>

      <section className="rounded-md border p-4" aria-labelledby="members-heading">
        <div className="mb-3 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <h2 id="members-heading" className="text-lg font-semibold">
              Members
            </h2>
            <ScopeBadge kind="organization" />
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={!activeOrg}
            onClick={users.reload}
          >
            Refresh
          </Button>
        </div>
        {!activeOrg ? (
          <EmptyState>
            {platformAdmin
              ? "Select an organization to list its members."
              : "No active organization. Members are not listed."}
          </EmptyState>
        ) : null}
        {users.loading ? <Loading>Loading members…</Loading> : null}
        {users.error ? (
          <ErrorState
            message={describeError(users.error, "Could not load members")}
            onRetry={users.reload}
          />
        ) : null}
        {users.data && rows.length === 0 ? (
          <EmptyState>No members in this organization.</EmptyState>
        ) : null}
        {activeOrg && rows.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Members of {activeOrg}</caption>
              <thead>
                <tr className="border-b">
                  <th scope="col" className="py-2 pr-3 font-medium">Email</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Roles</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Apps</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Status</th>
                  <th scope="col" className="py-2 font-medium">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((user) => (
                  <tr key={user.id} className="border-b">
                    <td className="py-2 pr-3">{user.email}</td>
                    <td className="py-2 pr-3">{user.roles.join(", ") || "—"}</td>
                    <td className="py-2 pr-3">{appsLabel(user.apps)}</td>
                    <td className="py-2 pr-3">
                      <StatusBadge status={user.status} />
                    </td>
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
    </AdminLayout>
  )
}
