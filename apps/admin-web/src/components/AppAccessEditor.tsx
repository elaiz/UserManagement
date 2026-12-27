import { useId, useState } from "react"
import { Button } from "@/components/ui/button"
import { ConfirmDialog } from "@/components/ConfirmDialog"
import { APP_OPTIONS, appsChanged, normalizeApps, type AppId } from "@/lib/apps"
import type { Impact } from "@/lib/impact"

/**
 * Controlled usm/mul checkboxes. Apps outside `ceiling` cannot be newly
 * granted, but an existing grant can still be cleared.
 */
export function AppCheckboxes({
  legend,
  value,
  onChange,
  ceiling,
  disabled = false,
}: {
  legend: string
  value: readonly string[]
  onChange: (apps: AppId[]) => void
  ceiling?: readonly string[]
  disabled?: boolean
}) {
  const hintId = useId()
  const blocked = ceiling ? APP_OPTIONS.filter((option) => !ceiling.includes(option.value)) : []
  return (
    <fieldset className="flex flex-col gap-1 text-sm" aria-describedby={blocked.length ? hintId : undefined}>
      <legend className="mb-1 font-medium">{legend}</legend>
      <div className="flex flex-wrap gap-4">
        {APP_OPTIONS.map((option) => {
          const checked = value.includes(option.value)
          const outside = Boolean(ceiling) && !ceiling?.includes(option.value)
          return (
            <label key={option.value} className="flex items-center gap-2">
              <input
                type="checkbox"
                className="size-4"
                checked={checked}
                disabled={disabled || (outside && !checked)}
                onChange={(event) =>
                  onChange(
                    normalizeApps(
                      event.target.checked
                        ? [...value, option.value]
                        : value.filter((app) => app !== option.value),
                    ),
                  )
                }
              />
              {option.label}
              {outside ? <span className="text-muted-foreground">(not allowed)</span> : null}
            </label>
          )
        })}
      </div>
      {blocked.length ? (
        <p id={hintId} className="text-muted-foreground">
          {blocked.map((option) => option.label).join(", ")}{" "}
          {blocked.length > 1 ? "are" : "is"} outside this organization's allowed apps.
        </p>
      ) : null}
    </fieldset>
  )
}

export function AppAccessEditor({
  legend = "Apps",
  value,
  ceiling,
  readOnly = false,
  confirmImpact,
  onSave,
}: {
  legend?: string
  value: readonly string[]
  ceiling?: readonly string[]
  readOnly?: boolean
  /** Return an impact to confirm before saving, or null to save directly. */
  confirmImpact?: (next: AppId[]) => Impact | null
  onSave: (apps: AppId[]) => Promise<void>
}) {
  const [draft, setDraft] = useState<AppId[] | null>(null)
  const [saving, setSaving] = useState(false)
  const selected = draft ?? normalizeApps(value)
  const changed = draft !== null && appsChanged(value, draft)

  const save = async () => {
    if (!changed) {
      return
    }
    setSaving(true)
    try {
      await onSave(selected)
    } finally {
      setDraft(null)
      setSaving(false)
    }
  }

  return (
    <div className="flex flex-wrap items-end gap-3">
      <AppCheckboxes
        legend={legend}
        value={selected}
        ceiling={ceiling}
        disabled={readOnly || saving}
        onChange={setDraft}
      />
      {readOnly ? null : (
        <ConfirmDialog
          trigger={
            <Button type="button" size="sm" disabled={!changed || saving}>
              {saving ? "Saving…" : "Save apps"}
            </Button>
          }
          impact={() => confirmImpact?.(selected) ?? null}
          onConfirm={save}
        />
      )}
    </div>
  )
}
