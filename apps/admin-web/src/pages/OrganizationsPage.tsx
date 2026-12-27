import { useState, type FormEvent } from "react"
import { Link, useNavigate } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { AppCheckboxes } from "@/components/AppAccessEditor"
import { EmptyState, ErrorState, Loading } from "@/components/AsyncState"
import { NoticeBanner } from "@/components/NoticeBanner"
import { PlatformGate } from "@/components/PlatformGate"
import { ScopeBadge } from "@/components/ScopeBadge"
import { useSession } from "@/auth/session-context"
import type { AdminContextValue } from "@/auth/use-admin-context"
import { useApiResource } from "@/hooks/use-api-resource"
import { createOrganization, listPlatformOrganizations } from "@/api/client"
import { organizationDetailPath, scopeLabel } from "@/lib/admin-views"
import { describeError, noticeFromError, type Notice } from "@/lib/api-errors"
import { appsLabel, type AppId } from "@/lib/apps"

function CreateOrganizationForm() {
  const session = useSession()
  const navigate = useNavigate()
  const [name, setName] = useState("")
  const [apps, setApps] = useState<AppId[]>(["usm"])
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState<Notice | null>(null)

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault()
    setNotice(null)
    setSaving(true)
    try {
      const token = await session.getAccessToken()
      const created = await createOrganization(token, { name: name.trim(), allowed_apps: apps })
      navigate(organizationDetailPath(created.id))
    } catch (err) {
      setNotice(
        noticeFromError(err, scopeLabel("platform"), {
          conflict: "Name already used. Choose another organization name.",
        }),
      )
      setSaving(false)
    }
  }

  return (
    <section className="rounded-md border p-4" aria-labelledby="create-org-heading">
      <div className="mb-3 flex items-center gap-2">
        <h2 id="create-org-heading" className="text-lg font-semibold">
          Create organization
        </h2>
        <ScopeBadge kind="platform" />
      </div>
      <form className="flex flex-col gap-3" onSubmit={onSubmit}>
        <label className="flex max-w-md flex-col gap-1 text-sm">
          Name
          <input
            className="h-9 rounded-md border bg-background px-3"
            required
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </label>
        <AppCheckboxes legend="Allowed apps" value={apps} onChange={setApps} disabled={saving} />
        <div>
          <Button type="submit" disabled={saving || !name.trim()}>
            {saving ? "Creating…" : "Create organization"}
          </Button>
        </div>
      </form>
      <div className="mt-3">
        <NoticeBanner notice={notice} />
      </div>
    </section>
  )
}

function OrganizationsContent({ admin }: { admin: AdminContextValue }) {
  const organizations = useApiResource(`${admin.contextKey}:organizations`, (token) =>
    listPlatformOrganizations(token),
  )
  const rows = organizations.data ?? []

  return (
    <>
      <CreateOrganizationForm />
      <section className="rounded-md border p-4" aria-labelledby="orgs-heading">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 id="orgs-heading" className="text-lg font-semibold">
            Organizations
          </h2>
          <Button type="button" variant="outline" size="sm" onClick={organizations.reload}>
            Refresh
          </Button>
        </div>
        {organizations.loading ? <Loading>Loading organizations…</Loading> : null}
        {organizations.error ? (
          <ErrorState
            message={describeError(organizations.error, "Could not load organizations")}
            onRetry={organizations.reload}
          />
        ) : null}
        {organizations.data && rows.length === 0 ? (
          <EmptyState>No organizations yet.</EmptyState>
        ) : null}
        {rows.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <caption className="sr-only">Organizations</caption>
              <thead>
                <tr className="border-b">
                  <th scope="col" className="py-2 pr-3 font-medium">Name</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Slug</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Status</th>
                  <th scope="col" className="py-2 pr-3 font-medium">Allowed apps</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((organization) => (
                  <tr key={organization.id} className="border-b">
                    <td className="py-2 pr-3">
                      <Link
                        className="font-medium underline-offset-4 hover:underline"
                        to={organizationDetailPath(organization.id)}
                      >
                        {organization.name}
                      </Link>
                    </td>
                    <td className="py-2 pr-3">{organization.slug}</td>
                    <td className="py-2 pr-3">
                      <Badge variant={organization.active ? "outline" : "destructive"}>
                        {organization.active ? "Active" : "Inactive"}
                      </Badge>
                    </td>
                    <td className="py-2 pr-3">{appsLabel(organization.allowed_apps)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>
    </>
  )
}

export function OrganizationsPage() {
  return <PlatformGate wide>{(admin) => <OrganizationsContent admin={admin} />}</PlatformGate>
}
