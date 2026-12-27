import { useState } from "react"
import { Link, Navigate, useParams } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { AdminLayout } from "@/components/AdminHeader"
import { AppAccessEditor } from "@/components/AppAccessEditor"
import { ErrorState, Loading } from "@/components/AsyncState"
import { ConfirmDialog } from "@/components/ConfirmDialog"
import { NoticeBanner } from "@/components/NoticeBanner"
import { RoleEditor } from "@/components/RoleEditor"
import { ScopeBadge, StatusBadge } from "@/components/ScopeBadge"
import { useSession } from "@/auth/session-context"
import { useAdminContext } from "@/auth/use-admin-context"
import { useApiResource } from "@/hooks/use-api-resource"
import {
  activeOrganizationId,
  detailScopeAllowed,
  usersListPath,
} from "@/lib/admin-context"
import { organizationDetailPath, personDetailPath, scopeLabel } from "@/lib/admin-views"
import { describeError, isForbidden, noticeFromError, type Notice } from "@/lib/api-errors"
import { appsLabel } from "@/lib/apps"
import { membershipSuspendImpact } from "@/lib/impact"
import { primaryRole, roleEditPolicy, roleLabel } from "@/lib/roles"
import {
  disableOrganizationMembership,
  disablePlatformUser,
  enableOrganizationMembership,
  enablePlatformUser,
  getOrganization,
  listOrganizationUsers,
  listPlatformUsers,
  replaceOrganizationUserApps,
  replaceOrganizationUserRoles,
  replacePlatformUserApps,
  replacePlatformUserRoles,
} from "@/api/client"

export function UserDetailPage() {
  const session = useSession()
  const admin = useAdminContext()
  const params = useParams()
  const [notice, setNotice] = useState<Notice | null>(null)

  const userId = params.id ?? ""
  const { context } = admin
  const platformAdmin = context.kind === "platform"
  const activeOrg = activeOrganizationId(context)
  const scopeAllowed = detailScopeAllowed(context, admin.urlOrg)
  const backPath = usersListPath(context)

  const row = useApiResource(
    scopeAllowed && userId && activeOrg ? `${admin.contextKey}:${userId}` : "",
    async (token) => {
      const users =
        platformAdmin && activeOrg
          ? await listPlatformUsers(token, activeOrg)
          : await listOrganizationUsers(token)
      return users.find((item) => item.id === userId) ?? null
    },
  )
  const organization = useApiResource(
    platformAdmin && scopeAllowed && activeOrg ? `${admin.contextKey}:organization` : "",
    (token) => getOrganization(token, activeOrg ?? ""),
  )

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

  const organizationName = organization.data?.name ?? activeOrg ?? ""
  const scope = scopeLabel("organization", organizationName)

  const write = async (action: (token: string) => Promise<unknown>, saved: string) => {
    if (!scopeAllowed || !activeOrg) {
      return
    }
    setNotice(null)
    try {
      const token = await session.getAccessToken()
      await action(token)
      setNotice({ kind: "saved", message: saved })
    } catch (err) {
      setNotice(noticeFromError(err, scope))
      if (isForbidden(err)) {
        admin.refresh()
      }
    }
    row.reload()
  }

  const user = row.data
  const policy = user
    ? roleEditPolicy({
        actor: platformAdmin ? "platform" : "organization",
        permissions: admin.permissions,
        currentRoles: user.roles,
      })
    : null
  const suspended = user?.status === "disabled"
  const membershipScope = { scope: "membership" as const, organization_id: activeOrg ?? "" }

  return (
    <AdminLayout
      admin={admin}
      actions={
        <Button asChild variant="outline">
          <Link to={backPath}>Back to members</Link>
        </Button>
      }
    >
      <NoticeBanner notice={notice} />

      <section className="rounded-md border p-4" aria-labelledby="membership-heading">
        <div className="mb-3 flex items-center gap-2">
          <h2 id="membership-heading" className="text-lg font-semibold">
            Membership
          </h2>
          <ScopeBadge kind="organization" />
        </div>
        {context.kind === "loading" ? <Loading>Checking organization context…</Loading> : null}
        {context.kind === "stale" || context.kind === "denied" || context.kind === "none" ? (
          <p className="text-sm text-muted-foreground">
            Editing is disabled until the organization context is valid.
          </p>
        ) : null}
        {(context.kind === "organization" || context.kind === "platform") && !scopeAllowed ? (
          <p role="alert" className="text-sm text-destructive">
            This membership is outside your active organization.
          </p>
        ) : null}
        {row.loading ? <Loading>Loading membership…</Loading> : null}
        {row.error ? (
          <ErrorState
            message={describeError(row.error, "Could not load this membership")}
            onRetry={row.reload}
          />
        ) : null}
        {scopeAllowed && !row.loading && !row.error && !user ? (
          <p className="text-sm text-muted-foreground">
            This user has no membership in {organizationName}.
          </p>
        ) : null}
        {user && policy && activeOrg ? (
          <div className="flex flex-col gap-4">
            <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
              <dt className="font-medium">Email</dt>
              <dd>{user.email}</dd>
              <dt className="font-medium">Organization</dt>
              <dd>{organizationName}</dd>
              <dt className="font-medium">Status</dt>
              <dd>
                <StatusBadge status={user.status} />
              </dd>
              <dt className="font-medium">Current role</dt>
              <dd>{roleLabel(primaryRole(user.roles))}</dd>
              <dt className="font-medium">Apps</dt>
              <dd>{appsLabel(user.apps)}</dd>
            </dl>
            <RoleEditor
              key={`roles:${admin.contextKey}:${userId}:${user.roles.join(",")}`}
              roles={user.roles}
              policy={policy}
              onSave={(roles) =>
                write(
                  (token) =>
                    platformAdmin
                      ? replacePlatformUserRoles(token, userId, activeOrg, roles)
                      : replaceOrganizationUserRoles(token, userId, roles),
                  `Role saved as ${roleLabel(primaryRole(roles))}.`,
                )
              }
            />
            {platformAdmin && organization.loading ? (
              <Loading>Loading organization…</Loading>
            ) : null}
            {platformAdmin && organization.error ? (
              <ErrorState
                message={describeError(organization.error, "Could not load organization")}
                onRetry={organization.reload}
              />
            ) : null}
            <AppAccessEditor
              key={`apps:${admin.contextKey}:${userId}:${user.apps.join(",")}`}
              legend="Apps in this organization"
              value={user.apps}
              ceiling={platformAdmin ? (organization.data?.allowed_apps ?? []) : undefined}
              readOnly={!admin.permissions.includes("admin:apps")}
              onSave={(apps) =>
                write(
                  (token) =>
                    platformAdmin
                      ? replacePlatformUserApps(token, userId, activeOrg, apps)
                      : replaceOrganizationUserApps(token, userId, apps),
                  `Apps saved as ${appsLabel(apps)}.`,
                )
              }
            />
            <div className="flex flex-col gap-2">
              <div>
                {suspended ? (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() =>
                      void write(
                        (token) =>
                          platformAdmin
                            ? enablePlatformUser(token, userId, membershipScope)
                            : enableOrganizationMembership(token, userId, activeOrg),
                        `Membership in ${organizationName} restored.`,
                      )
                    }
                  >
                    Restore in this organization
                  </Button>
                ) : (
                  <ConfirmDialog
                    trigger={
                      <Button type="button" size="sm" variant="destructive">
                        Suspend in this organization
                      </Button>
                    }
                    impact={() => membershipSuspendImpact(user.email, organizationName)}
                    onConfirm={() =>
                      write(
                        (token) =>
                          platformAdmin
                            ? disablePlatformUser(token, userId, membershipScope)
                            : disableOrganizationMembership(token, userId, activeOrg),
                        `Membership in ${organizationName} suspended.`,
                      )
                    }
                  />
                )}
              </div>
              <p className="text-sm text-muted-foreground">
                Suspension affects {organizationName} only. Account-wide disable is a platform
                action.
              </p>
            </div>
            {platformAdmin ? (
              <div className="flex flex-wrap gap-2">
                <Button asChild size="sm" variant="outline">
                  <Link to={personDetailPath(userId)}>Open in All People</Link>
                </Button>
                {user.roles.includes("admin") ? (
                  <Button asChild size="sm" variant="outline">
                    <Link to={organizationDetailPath(activeOrg)}>Manage administrators</Link>
                  </Button>
                ) : null}
              </div>
            ) : null}
          </div>
        ) : null}
      </section>
    </AdminLayout>
  )
}
