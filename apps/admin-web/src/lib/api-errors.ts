import { ApiError } from "@/api/client"

export function describeError(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    return `${err.status}: ${err.message}`
  }
  return err instanceof Error ? err.message : fallback
}

export type Notice =
  | { kind: "saved"; message: string }
  | { kind: "expired" }
  | { kind: "forbidden"; scope: string; message: string }
  | { kind: "missing"; scope: string }
  | { kind: "error"; message: string }

/**
 * Map a failed write to the USM-22 notice kinds. `scope` names the affected
 * scope in the message, for example "Organization: Org B".
 */
export function noticeFromError(
  err: unknown,
  scope: string,
  options: { conflict?: string; fallback?: string } = {},
): Notice {
  const fallback = options.fallback ?? "The change could not be saved"
  if (!(err instanceof ApiError)) {
    return { kind: "error", message: err instanceof Error ? err.message : fallback }
  }
  switch (err.status) {
    case 401:
      return { kind: "expired" }
    case 403:
      return { kind: "forbidden", scope, message: err.message }
    case 404:
      return { kind: "missing", scope }
    case 409:
      return { kind: "error", message: options.conflict ?? err.message }
    case 422:
      return { kind: "error", message: err.message }
    default:
      return { kind: "error", message: `${err.status}: ${err.message}` }
  }
}

export function isForbidden(err: unknown): boolean {
  return err instanceof ApiError && err.status === 403
}
