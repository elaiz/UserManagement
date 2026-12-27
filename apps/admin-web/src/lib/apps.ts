export type AppId = "usm" | "mul"

export const APP_OPTIONS: ReadonlyArray<{ value: AppId; label: string }> = [
  { value: "usm", label: "UserManagement" },
  { value: "mul", label: "MultiProcessor" },
]

export function appLabel(app: string): string {
  return APP_OPTIONS.find((option) => option.value === app)?.label ?? app
}

export function appsLabel(apps: readonly string[]): string {
  return apps.length ? apps.map(appLabel).join(", ") : "None"
}

/** Known apps in display order, duplicates and unknown values removed. */
export function normalizeApps(apps: readonly string[]): AppId[] {
  return APP_OPTIONS.map((option) => option.value).filter((app) => apps.includes(app))
}

export function appsChanged(current: readonly string[], next: readonly string[]): boolean {
  const a = new Set(current)
  const b = new Set(next)
  if (a.size !== b.size) {
    return true
  }
  return [...b].some((app) => !a.has(app))
}

export function removedApps(before: readonly string[], after: readonly string[]): string[] {
  return before.filter((app) => !after.includes(app))
}
