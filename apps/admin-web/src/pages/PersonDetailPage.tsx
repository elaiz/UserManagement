import { useState, type FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { AppAccessEditor, AppCheckboxes } from "@/components/AppAccessEditor"
import { ErrorState, Loading } from "@/components/AsyncState"
import { ConfirmDialog } from "@/components/ConfirmDialog"
import { NoticeBanner } from "@/components/NoticeBanner"
import { PlatformGate } from "@/components/PlatformGate"
import { RoleEditor } from "@/components/RoleEditor"
import { ScopeBadge, StatusBadge } from "@/components/ScopeBadge"
import { useSession } from "@/auth/session-context"
import type { AdminContextValue } from "@/auth/use-admin-context"
import { useApiResource } from "@/hooks/use-api-resource"
import {
  attachMembership,
  disablePlatformUser,
  enablePlatformUser,
  getIdentity,
  listOrganizationAdmins,
  listPlatformOrganizations,
  removeMembership,
  replacePlatformUserApps,
  replacePlatformUserRoles,
  type DirectoryEntry,
  type DirectoryMembership,
  type PlatformOrganization,
} from "@/api/client"
import { userDetailPath } from "@/lib/admin-context"
import { organizationDetailPath, scopeLabel } from "@/lib/admin-views"
import { describeError, isForbidden, noticeFromError, type Notice } from "@/lib/api-errors"
import { appsLabel, normalizeApps, type AppId } from "@/lib/apps"
import {
  accountDisableImpact,
  membershipSuspendImpact,
  remainingActiveAdmins,
  removeMembershipImpact,
} from "@/lib/impact"
import { roleEditPolicy, roleLabel, primaryRole, type AssignableRole } from "@/lib/roles"

type Write = (
  scope: string,
  action: (token: string) => Promise<unknown>,
  saved: string,
) => Promise<void>

function organizationName(membership: DirectoryMembership): string {
  return membership.organization_name ?? membership.organization_id
}

function AddMembershipForm({
  entry,
  organizations,
  write,
}: {
  entry: DirectoryEntry
  organizations: PlatformOrganization[]
  write: Write
}) {
  const [organizationId, setOrganizationId] = useState("")
  const [role, setRole] = useState<AssignableRole>("viewer")
  const [apps, setApps] = useState<AppId[]>([])
  const [saving, setSaving] = useState(false)
  const memberOf = new Set(entry.memberships.map((item) => item.organization_id))
  const available = organizations.filter((item) => !memberOf.has(item.id))
  const selected = available.find((item) => item.id === organizationId) ?? null
  const ceiling = selected?.allowed_apps ?? []

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (!selected) {
      return
    }
    setSaving(true)
    await write(
      scopeLabel("organization", selected.name),
      (token) =>
        attachMembership(token, entry.id, {
          organization_id: selected.id,
          roles: [role],
          apps: apps.filter((app) => ceiling.includes(app)),
          status: "invited",
        }),
      `Added to ${selected.name} as ${roleLabel(role)} (invited).`,
    )
    setOrganizationId("")
    setApps([])
    setSaving(false)
  }

  if (available.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        This person is already a member of every organization.
      </p>
    )
  }

  return (
    <form className="flex flex-col gap-3" onSubmit={onSubmit}>
      <div className="flex flex-wrap items-end gap-2">
        <label className="flex min-w-48 flex-col gap-1 text-sm">
          Organization
          <select
            className="h-9 rounded-md border bg-background px-3"
            value={organizationId}
            onChange={(event) => {
              const next = available.find((item) => item.id === event.target.value)
              setOrganizationId(event.target.value)
              setApps(normalizeApps(next?.allowed_apps.includes("usm") ? ["usm"] : []))
            }}
          >
            <option value="">Select an organization</option>
            {available.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
                {item.active ? "" : " (inactive)"}
              </option>
            ))}
          </select>
        </label>
        <label className="flex min-w-40 flex-col gap-1 text-sm">
          Role
          <select
            className="h-9 rounded-md border bg-background px-3"
            value={role}
            onChange={(event) => setRole(event.target.value as AssignableRole)}
          >
            <option value="viewer">Viewer</option>
            <option value="editor">Editor</option>
          </select>
        </label>
      </div>
      {selected ? (
        <AppCheckboxes
          legend="Membership apps"
          value={apps}
          onChange={setApps}
          ceiling={ceiling}
          disabled={saving}
        />
      ) : null}
      <p className="text-sm text-muted-foreground">
        The membership starts as invited. Administrators are appointed on the organization page.
      </p>
      <div>
        <Button type="submit" size="sm" disabled={!selected || saving}>
          {saving ? "Adding…" : "Add membership"}
        </Button>
      </div>
    </form>
  )
}

function MembershipCard({
  admin,
  entry,
  membership,
  ceiling,
  write,
}: {
  admin: AdminContextValue
  entry: DirectoryEntry
  membership: DirectoryMembership
  ceiling?: readonly string[]
  write: Write
}) {
  const session = useSession()
  const name = organizationName(membership)
  const scope = scopeLabel("organization", name)
  const orgId = membership.organization_id
  const suspended = membership.status === "disabled"
  const isAdmin = membership.roles.includes("admin")
  const policy = roleEditPolicy({
    actor: "platform",
    permissions: admin.permissions,
    currentRoles: membership.roles,
  })

  return (
    <section
      className="flex flex-col gap-3 rounded-md border p-4"
      aria-labelledby={`membership-${orgId}`}
    >
      <div className="flex flex-wrap items-center gap-2">
        <h3 id={`membership-${orgId}`} className="font-semibold">
          {name}
        </h3>
        <ScopeBadge kind="organization" />
        <StatusBadge status={membership.status} />
        {membership.organization_active ? null : (
          <Badge variant="destructive">Organization inactive</Badge>
        )}
        {isAdmin ? <Badge variant="secondary">Administrator</Badge> : null}
      </div>
      <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
        <dt className="font-medium">Roles</dt>
        <dd>{membership.roles.join(", ") || "—"}</dd>
        <dt className="font-medium">Effective apps</dt>
        <dd>{appsLabel(membership.effective_apps)}</dd>
      </dl>
      <RoleEditor
        key={`roles:${membership.roles.join(",")}`}
        roles={membership.roles}
        policy={policy}
        onSave={(roles) =>
          write(
            scope,
            (token) => replacePlatformUserRoles(token, entry.id, orgId, roles),
            `Role in ${name} saved as ${roleLabel(primaryRole(roles))}.`,
          )
        }
      />
      <AppAccessEditor
        key={`apps:${membership.apps.join(",")}`}
        legend="Membership apps"
        value={membership.apps}
        ceiling={ceiling}
        onSave={(apps) =>
          write(
            scope,
            (token) => replacePlatformUserApps(token, entry.id, orgId, apps),
            `Apps in ${name} saved as ${appsLabel(apps)}.`,
          )
        }
      />
      <div className="flex flex-wrap gap-2">
        {suspended ? (
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() =>
              void write(
                scope,
                (token) =>
                  enablePlatformUser(token, entry.id, { scope: "membership", organization_id: orgId }),
                `Membership in ${name} restored.`,
              )
            }
          >
            Restore in {name}
          </Button>
        ) : (
          <ConfirmDialog
            trigger={
              <Button type="button" size="sm" variant="outline">
                Suspend in {name}
              </Button>
            }
            impact={() => membershipSuspendImpact(entry.email, name)}
            onConfirm={() =>
              write(
                scope,
                (token) =>
                  disablePlatformUser(token, entry.id, { scope: "membership", organization_id: orgId }),
                `Membership in ${name} suspended.`,
              )
            }
          />
        )}
        <ConfirmDialog
          trigger={
            <Button type="button" size="sm" variant="destructive">
              Remove membership
            </Button>
          }
          impact={async () => {
            const remaining = isAdmin
              ? await session
                  .getAccessToken()
                  .then((token) => listOrganizationAdmins(token, orgId))
                  .then((admins) => remainingActiveAdmins(admins, entry.id))
                  .catch(() => null)
              : null
            return removeMembershipImpact(entry, orgId, remaining)
          }}
          onConfirm={() =>
            write(
              scope,
              (token) => removeMembership(token, entry.id, orgId),
              `Removed from ${name}.`,
            )
          }
        />
        <Button asChild size="sm" variant="outline">
          <Link to={userDetailPath(entry.id, orgId)}>Manage in organization</Link>
        </Button>
        <Button asChild size="sm" variant="ghost">
          <Link to={organizationDetailPath(orgId)}>Organization settings</Link>
        </Button>
      </div>
    </section>
  )
}

function PersonDetailContent({ admin, userId }: { admin: AdminContextValue; userId: string }) {
  const session = useSession()
  const [notice, setNotice] = useState<Notice | null>(null)
  const identity = useApiResource(`${admin.contextKey}:identity:${userId}`, (token) =>
    getIdentity(token, userId),
  )
  const organizations = useApiResource(`${admin.contextKey}:organizations`, (token) =>
    listPlatformOrganizations(token),
  )

  const write: Write = async (scope, action, saved) => {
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
    identity.reload()
  }

  if (identity.loading) {
    return <Loading>Loading person…</Loading>
  }
  const entry = identity.data
  if (identity.error || !entry) {
    return (
      <ErrorState
        message={describeError(identity.error, "Could not load this person")}
        onRetry={identity.reload}
      />
    )
  }

  const accountDisabled = entry.account_status === "disabled"
  const platformScope = scopeLabel("platform")
  const personalScope = scopeLabel("personal")
  const personalPolicy = roleEditPolicy({
    actor: "platform",
    permissions: admin.permissions,
    currentRoles: entry.personal.roles,
    scope: "personal",
  })

  return (
    <>
      <NoticeBanner notice={notice} />

      <section className="flex flex-col gap-3 rounded-md border p-4" aria-labelledby="account-heading">
        <div className="flex flex-wrap items-center gap-2">
          <h2 id="account-heading" className="text-2xl font-semibold">
            {entry.email}
          </h2>
          <ScopeBadge kind="platform" />
          {entry.independent ? <Badge variant="secondary">Independent</Badge> : null}
        </div>
        <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="font-medium">Id</dt>
          <dd className="break-all">{entry.id}</dd>
          <dt className="font-medium">Account</dt>
          <dd>
            <StatusBadge status={entry.account_status} />
          </dd>
        </dl>
        <div className="flex flex-col gap-1">
          {accountDisabled ? (
            <>
              <div>
                <Button
                  type="button"
                  size="sm"
                  onClick={() =>
                    void write(
                      platformScope,
                      (token) => enablePlatformUser(token, entry.id, { scope: "account" }),
                      "Account enabled.",
                    )
                  }
                >
                  Enable account
                </Button>
              </div>
              <p className="text-sm text-muted-foreground">
                Enabling the account does not restore suspended memberships.
              </p>
            </>
          ) : (
            <div>
              <ConfirmDialog
                trigger={
                  <Button type="button" size="sm" variant="destructive">
                    Disable account
                  </Button>
                }
                impact={() => accountDisableImpact(entry)}
                onConfirm={() =>
                  write(
                    platformScope,
                    (token) => disablePlatformUser(token, entry.id, { scope: "account" }),
                    "Account disabled.",
                  )
                }
              />
            </div>
          )}
        </div>
      </section>

      <section className="flex flex-col gap-3 rounded-md border p-4" aria-labelledby="personal-heading">
        <div className="flex flex-wrap items-center gap-2">
          <h2 id="personal-heading" className="text-lg font-semibold">
            Personal access
          </h2>
          <ScopeBadge kind="personal" />
          <StatusBadge status={entry.personal.status} />
        </div>
        <p className="text-sm text-muted-foreground">
          Personal grants apply outside any organization and are not limited by organization
          allowed apps.
        </p>
        <RoleEditor
          key={`roles:${entry.personal.roles.join(",")}`}
          label="Personal role"
          roles={entry.personal.roles}
          policy={personalPolicy}
          onSave={(roles) =>
            write(
              personalScope,
              (token) => replacePlatformUserRoles(token, entry.id, null, roles),
              `Personal role saved as ${roleLabel(primaryRole(roles))}.`,
            )
          }
        />
        <AppAccessEditor
          key={`apps:${entry.personal.apps.join(",")}`}
          legend="Personal apps"
          value={entry.personal.apps}
          onSave={(apps) =>
            write(
              personalScope,
              (token) => replacePlatformUserApps(token, entry.id, null, apps),
              `Personal apps saved as ${appsLabel(apps)}.`,
            )
          }
        />
      </section>

      <section className="flex flex-col gap-3" aria-labelledby="memberships-heading">
        <h2 id="memberships-heading" className="text-lg font-semibold">
          Memberships
        </h2>
        {entry.memberships.length === 0 ? (
          <p className="text-sm text-muted-foreground">
            Independent: this person has no organization membership.
          </p>
        ) : null}
        {organizations.loading ? <Loading>Loading organizations…</Loading> : null}
        {organizations.error ? (
          <ErrorState
            message={describeError(organizations.error, "Could not load organizations")}
            onRetry={organizations.reload}
          />
        ) : null}
        {entry.memberships.map((membership) => (
          <MembershipCard
            key={membership.organization_id}
            admin={admin}
            entry={entry}
            membership={membership}
            ceiling={
              organizations.data?.find((item) => item.id === membership.organization_id)
                ?.allowed_apps ?? []
            }
            write={write}
          />
        ))}
        <section className="flex flex-col gap-3 rounded-md border p-4" aria-labelledby="add-membership-heading">
          <h3 id="add-membership-heading" className="font-semibold">
            Add membership
          </h3>
          {organizations.loading ? <Loading>Loading organizations…</Loading> : null}
          {organizations.error ? (
            <ErrorState
              message={describeError(organizations.error, "Could not load organizations")}
              onRetry={organizations.reload}
            />
          ) : null}
          {organizations.data ? (
            <AddMembershipForm entry={entry} organizations={organizations.data} write={write} />
          ) : null}
        </section>
      </section>
    </>
  )
}

function PersonDetailRoute({ admin }: { admin: AdminContextValue }) {
  const params = useParams()
  const userId = params.id ?? ""
  return (
    <>
      <div>
        <Button asChild variant="outline" size="sm">
          <Link to="/people">Back to All People</Link>
        </Button>
      </div>
      <PersonDetailContent key={userId} admin={admin} userId={userId} />
    </>
  )
}

export function PersonDetailPage() {
  return <PlatformGate>{(admin) => <PersonDetailRoute admin={admin} />}</PlatformGate>
}
