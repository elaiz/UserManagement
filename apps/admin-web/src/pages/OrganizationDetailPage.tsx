import { useState, type FormEvent } from "react"
import { Link, useParams } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { AppAccessEditor } from "@/components/AppAccessEditor"
import { EmptyState, ErrorState, Loading } from "@/components/AsyncState"
import { ConfirmDialog } from "@/components/ConfirmDialog"
import { NoticeBanner } from "@/components/NoticeBanner"
import { PlatformGate } from "@/components/PlatformGate"
import { ScopeBadge, StatusBadge } from "@/components/ScopeBadge"
import { useSession } from "@/auth/session-context"
import type { AdminContextValue } from "@/auth/use-admin-context"
import { useApiResource } from "@/hooks/use-api-resource"
import {
  deactivateOrganization,
  designateOrganizationAdmin,
  getOrganization,
  listOrganizationAdmins,
  reactivateOrganization,
  renameOrganization,
  revokeOrganizationAdmin,
  searchDirectory,
  setOrganizationAllowedApps,
  type PlatformOrganization,
} from "@/api/client"
import { personDetailPath, scopeLabel } from "@/lib/admin-views"
import { describeError, isForbidden, noticeFromError, type Notice } from "@/lib/api-errors"
import { appointEmptyMessage } from "@/lib/appoint"
import { appsLabel } from "@/lib/apps"
import { PAGE_SIZE, hasNextPage } from "@/lib/directory-query"
import {
  allowedAppsImpact,
  deactivateImpact,
  designateAdminImpact,
  remainingActiveAdmins,
  revokeAdminImpact,
} from "@/lib/impact"

function RenameForm({
  organization,
  onRename,
}: {
  organization: PlatformOrganization
  onRename: (name: string) => Promise<void>
}) {
  const [name, setName] = useState(organization.name)
  const [saving, setSaving] = useState(false)
  const trimmed = name.trim()
  const changed = Boolean(trimmed) && trimmed !== organization.name

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    if (!changed) {
      return
    }
    setSaving(true)
    try {
      await onRename(trimmed)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="flex flex-wrap items-end gap-2" onSubmit={onSubmit}>
      <label className="flex min-w-64 flex-1 flex-col gap-1 text-sm">
        Name
        <input
          className="h-9 rounded-md border bg-background px-3"
          required
          value={name}
          onChange={(event) => setName(event.target.value)}
        />
      </label>
      <Button type="submit" size="sm" disabled={!changed || saving}>
        {saving ? "Saving…" : "Rename"}
      </Button>
    </form>
  )
}

function memberPageSummary(total: number, offset: number, count: number, search: string): string {
  if (total === 0 || count === 0) {
    return search ? "No members match this search." : "No members on this page."
  }
  return `Showing ${offset + 1}–${offset + count} of ${total}`
}

function OrganizationDetailContent({
  admin,
  organizationId,
}: {
  admin: AdminContextValue
  organizationId: string
}) {
  const session = useSession()
  const [notice, setNotice] = useState<Notice | null>(null)
  const [candidateId, setCandidateId] = useState("")
  const [memberQuery, setMemberQuery] = useState("")
  const [memberSearch, setMemberSearch] = useState("")
  const [memberPage, setMemberPage] = useState(0)
  const baseKey = `${admin.contextKey}:organization:${organizationId}`

  const organization = useApiResource(baseKey, (token) => getOrganization(token, organizationId))
  const admins = useApiResource(`${baseKey}:admins`, (token) =>
    listOrganizationAdmins(token, organizationId),
  )
  const members = useApiResource(
    `${baseKey}:members:${memberSearch}:${memberPage}`,
    (token) =>
      searchDirectory(token, {
        scope: "organization",
        organization_id: organizationId,
        q: memberSearch || undefined,
        offset: memberPage * PAGE_SIZE,
        limit: PAGE_SIZE,
      }),
  )

  const org = organization.data
  const scope = scopeLabel("organization", org?.name ?? organizationId)
  const adminRows = admins.data ?? []
  const adminIds = new Set(adminRows.map((row) => row.id))
  const candidates = (members.data?.items ?? []).filter((entry) => !adminIds.has(entry.id))
  const candidate = candidates.find((entry) => entry.id === candidateId) ?? null

  const reloadAll = () => {
    organization.reload()
    admins.reload()
    members.reload()
  }

  const write = async (action: (token: string) => Promise<unknown>, saved: string) => {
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
    reloadAll()
  }

  const applyMemberSearch = (event: FormEvent) => {
    event.preventDefault()
    setCandidateId("")
    setMemberPage(0)
    setMemberSearch(memberQuery.trim())
  }

  if (organization.loading) {
    return <Loading>Loading organization…</Loading>
  }
  if (organization.error || !org) {
    return (
      <ErrorState
        message={describeError(organization.error, "Could not load this organization")}
        onRetry={organization.reload}
      />
    )
  }

  return (
    <>
      <NoticeBanner notice={notice} />

      <section className="flex flex-col gap-3 rounded-md border p-4" aria-labelledby="org-heading">
        <div className="flex flex-wrap items-center gap-2">
          <h2 id="org-heading" className="text-2xl font-semibold">
            {org.name}
          </h2>
          <ScopeBadge kind="organization" />
          <Badge variant={org.active ? "outline" : "destructive"}>
            {org.active ? "Active" : "Inactive"}
          </Badge>
        </div>
        <dl className="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
          <dt className="font-medium">Id</dt>
          <dd>{org.id}</dd>
          <dt className="font-medium">Slug</dt>
          <dd>{org.slug}</dd>
        </dl>
        <div className="flex flex-wrap gap-2">
          <Button asChild size="sm" variant="outline">
            <Link to={`/users?org=${encodeURIComponent(org.id)}`}>Manage members</Link>
          </Button>
          <Button asChild size="sm" variant="outline">
            <Link to={`/people?scope=organization&org=${encodeURIComponent(org.id)}`}>
              View in All People
            </Link>
          </Button>
        </div>
      </section>

      <section className="flex flex-col gap-4 rounded-md border p-4" aria-labelledby="settings-heading">
        <h2 id="settings-heading" className="text-lg font-semibold">
          Settings
        </h2>
        <RenameForm
          key={`name:${org.name}`}
          organization={org}
          onRename={(name) =>
            write((token) => renameOrganization(token, org.id, name), `Renamed to ${name}.`)
          }
        />
        <AppAccessEditor
          key={`apps:${org.allowed_apps.join(",")}`}
          legend="Allowed apps"
          value={org.allowed_apps}
          confirmImpact={(next) => allowedAppsImpact(org, org.allowed_apps, next)}
          onSave={(apps) =>
            write(
              (token) => setOrganizationAllowedApps(token, org.id, apps),
              `Allowed apps saved as ${appsLabel(apps)}.`,
            )
          }
        />
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-medium">Status:</span>
          {org.active ? (
            <ConfirmDialog
              trigger={
                <Button type="button" size="sm" variant="destructive">
                  Deactivate organization
                </Button>
              }
              impact={async () => {
                const count = await session
                  .getAccessToken()
                  .then((token) =>
                    searchDirectory(token, {
                      scope: "organization",
                      organization_id: org.id,
                      limit: 1,
                    }),
                  )
                  .then((page) => page.total)
                  .catch(() => null)
                return deactivateImpact(org, count)
              }}
              onConfirm={() =>
                write((token) => deactivateOrganization(token, org.id), `${org.name} deactivated.`)
              }
            />
          ) : (
            <Button
              type="button"
              size="sm"
              onClick={() =>
                void write(
                  (token) => reactivateOrganization(token, org.id),
                  `${org.name} reactivated.`,
                )
              }
            >
              Reactivate organization
            </Button>
          )}
        </div>
      </section>

      <section className="flex flex-col gap-4 rounded-md border p-4" aria-labelledby="admins-heading">
        <h2 id="admins-heading" className="text-lg font-semibold">
          Administrators
        </h2>
        {admins.loading ? <Loading>Loading administrators…</Loading> : null}
        {admins.error ? (
          <ErrorState
            message={describeError(admins.error, "Could not load administrators")}
            onRetry={admins.reload}
          />
        ) : null}
        {admins.data && adminRows.length === 0 ? (
          <EmptyState>{org.name} has no administrator.</EmptyState>
        ) : null}
        {adminRows.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Administrators of {org.name}</caption>
              <thead>
                <tr className="border-b">
                  <th scope="col" className="py-2 pr-3 font-medium">Email</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Status</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Apps</th>
                  <th scope="col" className="py-2 font-medium">
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {adminRows.map((row) => (
                  <tr key={row.id} className="border-b">
                    <td className="py-2 pr-3">
                      <Link className="underline-offset-4 hover:underline" to={personDetailPath(row.id)}>
                        {row.email}
                      </Link>
                    </td>
                    <td className="py-2 pr-3">
                      <StatusBadge status={row.status} />
                    </td>
                    <td className="py-2 pr-3">{appsLabel(row.apps)}</td>
                    <td className="py-2">
                      <ConfirmDialog
                        trigger={
                          <Button type="button" size="sm" variant="outline">
                            Revoke
                          </Button>
                        }
                        impact={() =>
                          revokeAdminImpact(org, row.email, remainingActiveAdmins(adminRows, row.id))
                        }
                        onConfirm={() =>
                          write(
                            (token) => revokeOrganizationAdmin(token, org.id, row.id),
                            `${row.email} is no longer an administrator of ${org.name}.`,
                          )
                        }
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}

        <div className="flex flex-col gap-2">
          <h3 className="font-medium">Appoint administrator</h3>
          <p className="text-sm text-muted-foreground">
            Only existing members of {org.name} can be appointed. To appoint someone else,
            add a membership from <Link className="underline" to="/people">All People</Link>{" "}
            first.
          </p>
          <form className="flex flex-wrap items-end gap-2" role="search" onSubmit={applyMemberSearch}>
            <label className="flex min-w-64 flex-1 flex-col gap-1 text-sm">
              Search members
              <input
                className="h-9 rounded-md border bg-background px-3"
                type="search"
                value={memberQuery}
                onChange={(event) => setMemberQuery(event.target.value)}
              />
            </label>
            <Button type="submit" size="sm" variant="outline">
              Search
            </Button>
          </form>
          {members.loading ? <Loading>Loading members…</Loading> : null}
          {members.error ? (
            <ErrorState
              message={describeError(members.error, "Could not load members")}
              onRetry={members.reload}
            />
          ) : null}
          {members.data && !members.error ? (
            <p role="status" aria-live="polite" className="text-sm text-muted-foreground">
              {memberPageSummary(
                members.data.total,
                members.data.offset,
                members.data.items.length,
                memberSearch,
              )}
            </p>
          ) : null}
          {members.data && candidates.length === 0 ? (
            <EmptyState>
              {appointEmptyMessage(members.data, memberSearch, adminRows.length)}
            </EmptyState>
          ) : null}
          {candidates.length > 0 ? (
            <div className="flex flex-wrap items-end gap-2">
              <label className="flex min-w-64 flex-col gap-1 text-sm">
                Member
                <select
                  className="h-9 rounded-md border bg-background px-3"
                  value={candidateId}
                  onChange={(event) => setCandidateId(event.target.value)}
                >
                  <option value="">Select a member</option>
                  {candidates.map((entry) => (
                    <option key={entry.id} value={entry.id}>
                      {entry.email}
                    </option>
                  ))}
                </select>
              </label>
              <ConfirmDialog
                trigger={
                  <Button type="button" size="sm" disabled={!candidate}>
                    Appoint administrator
                  </Button>
                }
                impact={() => (candidate ? designateAdminImpact(org, candidate.email) : null)}
                onConfirm={async () => {
                  if (!candidate) {
                    return
                  }
                  setCandidateId("")
                  await write(
                    (token) => designateOrganizationAdmin(token, org.id, candidate.id),
                    `${candidate.email} is now an administrator of ${org.name}.`,
                  )
                }}
              />
            </div>
          ) : null}
          {members.data &&
          (memberPage > 0 ||
            hasNextPage(members.data.total, members.data.offset, members.data.items.length)) ? (
            <nav aria-label="Member pagination" className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={memberPage === 0}
                onClick={() => {
                  setCandidateId("")
                  setMemberPage((page) => page - 1)
                }}
              >
                Previous
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                disabled={
                  !hasNextPage(members.data.total, members.data.offset, members.data.items.length)
                }
                onClick={() => {
                  setCandidateId("")
                  setMemberPage((page) => page + 1)
                }}
              >
                Next
              </Button>
            </nav>
          ) : null}
        </div>
      </section>
    </>
  )
}

function OrganizationDetailRoute({ admin }: { admin: AdminContextValue }) {
  const params = useParams()
  const organizationId = params.id ?? ""
  return (
    <>
      <div>
        <Button asChild variant="outline" size="sm">
          <Link to="/organizations">Back to organizations</Link>
        </Button>
      </div>
      <OrganizationDetailContent key={organizationId} admin={admin} organizationId={organizationId} />
    </>
  )
}

export function OrganizationDetailPage() {
  return <PlatformGate>{(admin) => <OrganizationDetailRoute admin={admin} />}</PlatformGate>
}
