import { useState, type FormEvent } from "react"
import { Link, useNavigate, useSearchParams } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { AppCheckboxes } from "@/components/AppAccessEditor"
import { EmptyState, ErrorState, Loading } from "@/components/AsyncState"
import { NoticeBanner } from "@/components/NoticeBanner"
import { PlatformGate } from "@/components/PlatformGate"
import { ScopeBadge, StatusBadge } from "@/components/ScopeBadge"
import { useSession } from "@/auth/session-context"
import type { AdminContextValue } from "@/auth/use-admin-context"
import { useApiResource } from "@/hooks/use-api-resource"
import {
  listPlatformOrganizations,
  onboardIdentity,
  searchDirectory,
  type DirectoryScope,
  type PlatformOrganization,
} from "@/api/client"
import { personDetailPath, scopeLabel } from "@/lib/admin-views"
import { describeError, noticeFromError, type Notice } from "@/lib/api-errors"
import { appsLabel, type AppId } from "@/lib/apps"
import {
  hasNextPage,
  membershipSummary,
  pageSummary,
  parseDirectoryFilters,
  queryKey,
  serializeDirectoryFilters,
  toApiQuery,
  updateFilters,
  type DirectoryFilters,
} from "@/lib/directory-query"
import type { AssignableRole } from "@/lib/roles"

const SCOPE_OPTIONS: ReadonlyArray<{ value: DirectoryScope; label: string }> = [
  { value: "all", label: "All people" },
  { value: "independent", label: "Independent only" },
  { value: "organization", label: "Organization" },
]

function FilterForm({
  filters,
  organizations,
  onChange,
}: {
  filters: DirectoryFilters
  organizations: PlatformOrganization[]
  onChange: (patch: Partial<DirectoryFilters>) => void
}) {
  const [q, setQ] = useState(filters.q)
  return (
    <form
      className="flex flex-wrap items-end gap-2"
      role="search"
      onSubmit={(event) => {
        event.preventDefault()
        onChange({ q })
      }}
    >
      <label className="flex min-w-64 flex-1 flex-col gap-1 text-sm">
        Search email or id
        <input
          className="h-9 rounded-md border bg-background px-3"
          type="search"
          value={q}
          onChange={(event) => setQ(event.target.value)}
        />
      </label>
      <label className="flex min-w-40 flex-col gap-1 text-sm">
        Show
        <select
          className="h-9 rounded-md border bg-background px-3"
          value={filters.scope}
          onChange={(event) => onChange({ scope: event.target.value as DirectoryScope, q })}
        >
          {SCOPE_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </label>
      {filters.scope === "organization" ? (
        <label className="flex min-w-48 flex-col gap-1 text-sm">
          Organization
          <select
            className="h-9 rounded-md border bg-background px-3"
            value={filters.org}
            onChange={(event) => onChange({ org: event.target.value, q })}
          >
            <option value="">Select an organization</option>
            {filters.org && !organizations.some((item) => item.id === filters.org) ? (
              <option value={filters.org}>{filters.org}</option>
            ) : null}
            {organizations.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
                {item.active ? "" : " (inactive)"}
              </option>
            ))}
          </select>
        </label>
      ) : null}
      <Button type="submit">Search</Button>
    </form>
  )
}

function InviteIndependentForm() {
  const session = useSession()
  const navigate = useNavigate()
  const [email, setEmail] = useState("")
  const [subject, setSubject] = useState("")
  const [role, setRole] = useState<AssignableRole>("viewer")
  const [apps, setApps] = useState<AppId[]>(["usm"])
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState<Notice | null>(null)

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setNotice(null)
    setSaving(true)
    try {
      const token = await session.getAccessToken()
      const created = await onboardIdentity(token, {
        email: email.trim(),
        ...(subject.trim() ? { subject: subject.trim() } : {}),
        roles: [role],
        apps,
      })
      navigate(personDetailPath(created.id))
    } catch (err) {
      setNotice(
        noticeFromError(err, scopeLabel("personal"), {
          conflict: "An identity with this email or subject already exists. Identities are never linked by email.",
        }),
      )
      setSaving(false)
    }
  }

  return (
    <section className="rounded-md border p-4" aria-labelledby="invite-independent-heading">
      <div className="mb-3 flex items-center gap-2">
        <h2 id="invite-independent-heading" className="text-lg font-semibold">
          Invite independent user
        </h2>
        <ScopeBadge kind="personal" />
      </div>
      <p className="mb-3 text-sm text-muted-foreground">
        Creates an identity with personal access only and no organization membership.
      </p>
      <form className="flex flex-col gap-3" onSubmit={onSubmit}>
        <div className="flex flex-wrap items-end gap-2">
          <label className="flex min-w-64 flex-1 flex-col gap-1 text-sm">
            Email
            <input
              className="h-9 rounded-md border bg-background px-3"
              type="email"
              required
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </label>
          <label className="flex min-w-64 flex-1 flex-col gap-1 text-sm">
            Auth0 subject (optional)
            <input
              className="h-9 rounded-md border bg-background px-3"
              value={subject}
              placeholder="google-oauth2|123"
              onChange={(event) => setSubject(event.target.value)}
            />
          </label>
          <label className="flex min-w-40 flex-col gap-1 text-sm">
            Personal role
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
        <AppCheckboxes legend="Personal apps" value={apps} onChange={setApps} disabled={saving} />
        <div>
          <Button type="submit" disabled={saving || !email.trim()}>
            {saving ? "Inviting…" : "Invite independent user"}
          </Button>
        </div>
      </form>
      <div className="mt-3">
        <NoticeBanner notice={notice} />
      </div>
    </section>
  )
}

function PeopleContent({ admin }: { admin: AdminContextValue }) {
  const [searchParams, setSearchParams] = useSearchParams()
  const filters = parseDirectoryFilters(searchParams)
  const apiQuery = toApiQuery(filters)

  const organizations = useApiResource(`${admin.contextKey}:organizations`, (token) =>
    listPlatformOrganizations(token),
  )
  const directory = useApiResource(
    apiQuery ? `${admin.contextKey}|${queryKey(filters)}` : "",
    (token) => searchDirectory(token, apiQuery ?? { scope: "all" }),
  )

  const page = directory.data
  const rows = page?.items ?? []

  const applyFilters = (patch: Partial<DirectoryFilters>) => {
    setSearchParams(serializeDirectoryFilters(updateFilters(filters, patch)))
  }

  return (
    <>
      <section className="flex flex-col gap-4 rounded-md border p-4" aria-labelledby="people-heading">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <h2 id="people-heading" className="text-lg font-semibold">
              All People
            </h2>
            <ScopeBadge kind="platform" />
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={!apiQuery}
            onClick={directory.reload}
          >
            Refresh
          </Button>
        </div>
        <FilterForm
          key={queryKey({ ...filters, page: 0 })}
          filters={filters}
          organizations={organizations.data ?? []}
          onChange={applyFilters}
        />
        {organizations.error ? (
          <ErrorState
            message={describeError(organizations.error, "Could not load organizations")}
            onRetry={organizations.reload}
          />
        ) : null}
        {!apiQuery ? <EmptyState>Pick an organization to list its members.</EmptyState> : null}
        {directory.loading ? <Loading>Loading people…</Loading> : null}
        {directory.error ? (
          <ErrorState
            message={describeError(directory.error, "Could not load people")}
            onRetry={directory.reload}
          />
        ) : null}
        {page && !directory.error ? (
          <p role="status" aria-live="polite" className="text-sm text-muted-foreground">
            {pageSummary(page.total, page.offset, rows.length)}
          </p>
        ) : null}
        {rows.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <caption className="sr-only">People matching the current filters</caption>
              <thead>
                <tr className="border-b">
                  <th scope="col" className="py-2 pr-3 font-medium">Email</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Account</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Memberships</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Personal apps</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((entry) => (
                  <tr key={entry.id} className="border-b">
                    <td className="py-2 pr-3">
                      <Link
                        className="font-medium underline-offset-4 hover:underline"
                        to={personDetailPath(entry.id)}
                      >
                        {entry.email}
                      </Link>
                    </td>
                    <td className="py-2 pr-3">
                      <StatusBadge status={entry.account_status} />
                    </td>
                    <td className="py-2 pr-3">{membershipSummary(entry)}</td>
                    <td className="py-2 pr-3">{appsLabel(entry.personal.apps)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
        {page && (filters.page > 0 || hasNextPage(page.total, page.offset, rows.length)) ? (
          <nav aria-label="Pagination" className="flex gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={filters.page === 0}
              onClick={() => applyFilters({ page: filters.page - 1 })}
            >
              Previous
            </Button>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={!hasNextPage(page.total, page.offset, rows.length)}
              onClick={() => applyFilters({ page: filters.page + 1 })}
            >
              Next
            </Button>
          </nav>
        ) : null}
      </section>
      <InviteIndependentForm />
    </>
  )
}

export function PeoplePage() {
  return <PlatformGate wide>{(admin) => <PeopleContent admin={admin} />}</PlatformGate>
}
