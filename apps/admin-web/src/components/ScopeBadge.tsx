import { Badge } from "@/components/ui/badge"
import { scopeLabel, type ScopeKind } from "@/lib/admin-views"

export function ScopeBadge({ kind }: { kind: ScopeKind }) {
  return (
    <Badge variant={kind === "platform" ? "default" : kind === "organization" ? "secondary" : "outline"}>
      {scopeLabel(kind)}
    </Badge>
  )
}

export function StatusBadge({ status }: { status: string }) {
  const variant = status === "active" ? "outline" : status === "disabled" ? "destructive" : "secondary"
  return <Badge variant={variant}>{status}</Badge>
}
