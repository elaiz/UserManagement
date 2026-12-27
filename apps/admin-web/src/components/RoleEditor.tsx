import { useState, type FormEvent } from "react"
import { Button } from "@/components/ui/button"
import {
  primaryRole,
  roleLabel,
  rolesChanged,
  ROLE_OPTIONS,
  type AssignableRole,
  type RoleEditPolicy,
} from "@/lib/roles"

export function RoleEditor({
  roles,
  policy,
  onSave,
  label = "Role",
}: {
  roles: readonly string[]
  policy: RoleEditPolicy
  onSave: (roles: AssignableRole[]) => Promise<void>
  label?: string
}) {
  const [pending, setPending] = useState<AssignableRole | null>(null)
  const [saving, setSaving] = useState(false)
  const current = primaryRole(roles)

  if (!policy.editable) {
    return (
      <div className="flex flex-col gap-1 text-sm">
        <p>
          <span className="font-medium">{label}:</span> {roleLabel(current)}
        </p>
        {policy.reason ? <p className="text-muted-foreground">{policy.reason}</p> : null}
      </div>
    )
  }

  const selected = pending ?? current ?? ""
  const changed = pending !== null && rolesChanged(roles, [pending])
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
        {label}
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
      <Button type="submit" size="sm" disabled={!changed || saving}>
        {saving ? "Saving…" : "Save role"}
      </Button>
    </form>
  )
}
