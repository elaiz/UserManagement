import { useEffect, useState } from "react"
import { Button } from "@/components/ui/button"
import { useSession } from "@/auth/session-context"
import { ApiError, listPlatformOrganizations, type PlatformOrganization } from "@/api/client"
import type { AdminContext } from "@/lib/admin-context"

type OrganizationsResult = {
  organizations: PlatformOrganization[]
  error: string | null
}

export function OrgContextChip({
  context,
  onSelectOrg,
}: {
  context: AdminContext
  /** When set, platform admins can choose the organization filter. */
  onSelectOrg?: (organizationId: string | null) => void
}) {
  const session = useSession()
  const [result, setResult] = useState<OrganizationsResult | null>(null)
  const getAccessToken = session.getAccessToken
  const isPlatform = context.kind === "platform"

  useEffect(() => {
    if (!isPlatform) {
      return
    }
    let cancelled = false
    void getAccessToken()
      .then((token) => listPlatformOrganizations(token))
      .then((organizations) => {
        if (!cancelled) {
          setResult({ organizations, error: null })
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          const message =
            err instanceof ApiError
              ? `${err.status}: ${err.message}`
              : err instanceof Error
                ? err.message
                : "Could not load organizations"
          setResult({ organizations: [], error: message })
        }
      })
    return () => {
      cancelled = true
    }
  }, [getAccessToken, isPlatform])

  if (context.kind === "loading") {
    return <p className="text-sm text-muted-foreground">Organization: checking…</p>
  }

  if (context.kind === "stale") {
    return (
      <div role="alert" className="rounded-md border border-destructive p-3 text-sm">
        <p className="font-medium text-destructive">Organization context is out of date</p>
        <p className="text-muted-foreground">
          The server session is for {context.sessionOrgId || "no organization"}, but
          this page was signed in for {context.claimsOrgId || "no organization"}.
          Editing is disabled until you re-authorize.
        </p>
        <Button
          type="button"
          size="sm"
          className="mt-2"
          onClick={() => session.switchContext(context.claimsOrgId || undefined)}
        >
          Re-authorize
        </Button>
      </div>
    )
  }

  if (context.kind === "denied") {
    if (context.status === 401) {
      return (
        <div role="alert" className="rounded-md border border-destructive p-3 text-sm">
          <p className="font-medium text-destructive">Your session expired</p>
          <Button type="button" size="sm" className="mt-2" onClick={() => session.signIn()}>
            Sign in
          </Button>
        </div>
      )
    }
    return (
      <div role="alert" className="rounded-md border border-destructive p-3 text-sm">
        <p className="font-medium text-destructive">Organization context denied</p>
        <p className="text-muted-foreground">
          {context.message || "The server rejected this session."} Editing is disabled.
        </p>
      </div>
    )
  }

  if (context.kind === "none") {
    return (
      <p className="text-sm text-muted-foreground">
        Organization: none. Editing is disabled.
      </p>
    )
  }

  if (context.kind === "organization") {
    return (
      <p className="text-sm">
        <span className="rounded-full border px-3 py-1">
          Organization: {context.organizationId}
        </span>
      </p>
    )
  }

  const organizations = result?.organizations ?? []
  const selected = organizations.find((item) => item.id === context.organizationId)
  const label = selected?.name || context.organizationId

  return (
    <div className="flex flex-col gap-2 text-sm">
      <p>
        <span className="rounded-full border px-3 py-1">
          Organization: {label || "none selected"}
        </span>
        <span className="ml-2 text-muted-foreground">Platform Super Administrator</span>
      </p>
      {onSelectOrg ? (
        <label className="flex max-w-sm flex-col gap-1">
          Active organization
          <select
            className="h-9 rounded-md border bg-background px-3"
            value={context.organizationId ?? ""}
            onChange={(event) => onSelectOrg(event.target.value || null)}
          >
            <option value="">Select an organization</option>
            {context.organizationId && !selected ? (
              <option value={context.organizationId}>{context.organizationId}</option>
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
      {result?.error ? <p className="text-destructive">{result.error}</p> : null}
    </div>
  )
}
