import type { ReactNode } from "react"
import { Button } from "@/components/ui/button"

export function Loading({ children = "Loading…" }: { children?: ReactNode }) {
  return (
    <p role="status" aria-live="polite" className="text-sm">
      {children}
    </p>
  )
}

export function ErrorState({
  message,
  onRetry,
}: {
  message: string
  onRetry?: () => void
}) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-2 text-sm">
      <p className="text-destructive">{message}</p>
      {onRetry ? (
        <Button type="button" size="sm" variant="outline" onClick={onRetry}>
          Retry
        </Button>
      ) : null}
    </div>
  )
}

export function EmptyState({ children }: { children: ReactNode }) {
  return <p className="text-sm text-muted-foreground">{children}</p>
}
