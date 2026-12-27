import { useCallback, useEffect, useEffectEvent, useState } from "react"
import { useSession } from "@/auth/session-context"

type Loaded<T> = {
  key: string
  baseKey: string
  data: T | null
  error: unknown
}

export type ApiResource<T> = {
  data: T | null
  error: unknown
  /** True until the first response for the current key arrives. */
  loading: boolean
  reload: () => void
}

/**
 * Load `load(token)` whenever `key` changes; an empty key sends nothing.
 * Data from another key is never shown, so a context or filter change clears
 * prior rows. `reload` keeps the current rows visible until the refetch lands.
 */
export function useApiResource<T>(
  key: string,
  load: (accessToken: string) => Promise<T>,
): ApiResource<T> {
  const session = useSession()
  const getAccessToken = session.getAccessToken
  const [loaded, setLoaded] = useState<Loaded<T> | null>(null)
  const [nonce, setNonce] = useState(0)
  const fetchKey = key ? `${key}#${nonce}` : ""
  const run = useEffectEvent((token: string) => load(token))

  useEffect(() => {
    if (!fetchKey) {
      return
    }
    let cancelled = false
    void getAccessToken()
      .then((token) => run(token))
      .then((data) => {
        if (!cancelled) {
          setLoaded({ key: fetchKey, baseKey: key, data, error: null })
        }
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          setLoaded({ key: fetchKey, baseKey: key, data: null, error })
        }
      })
    return () => {
      cancelled = true
    }
  }, [fetchKey, getAccessToken, key])

  const reload = useCallback(() => setNonce((value) => value + 1), [])
  const current = key && loaded?.key === fetchKey ? loaded : null
  const previous = key && loaded?.baseKey === key ? loaded : null
  return {
    data: (current ?? previous)?.data ?? null,
    error: current?.error ?? null,
    loading: Boolean(key) && !current && !previous?.data,
    reload,
  }
}
