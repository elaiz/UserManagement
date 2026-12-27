import { Button } from "@/components/ui/button"
import { useSession } from "@/auth/session-context"
import type { Notice } from "@/lib/api-errors"

export function NoticeBanner({ notice }: { notice: Notice | null }) {
  const session = useSession()
  if (!notice) {
    return null
  }
  const isError = notice.kind !== "saved"
  return (
    <section
      role={isError ? "alert" : "status"}
      aria-live={isError ? "assertive" : "polite"}
      className="rounded-md border p-3 text-sm"
    >
      {notice.kind === "saved" ? <p>{notice.message}</p> : null}
      {notice.kind === "expired" ? (
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-destructive">Your session expired.</p>
          <Button type="button" size="sm" onClick={() => session.signIn()}>
            Sign in
          </Button>
        </div>
      ) : null}
      {notice.kind === "forbidden" ? (
        <p className="text-destructive">
          You are not allowed to make this change in {notice.scope}.
          {notice.message && notice.message !== "Forbidden" ? ` ${notice.message}.` : ""}
        </p>
      ) : null}
      {notice.kind === "missing" ? (
        <p className="text-destructive">
          This record no longer exists in {notice.scope}. Reload to see the current state.
        </p>
      ) : null}
      {notice.kind === "error" ? <p className="text-destructive">{notice.message}</p> : null}
    </section>
  )
}
