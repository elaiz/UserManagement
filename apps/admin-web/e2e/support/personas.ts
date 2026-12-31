import { readFileSync } from "node:fs"
import path from "node:path"
import type { APIRequestContext, APIResponse, Page } from "@playwright/test"
import { ADMIN_WEB_DIR, API_BASE } from "./env"

export type PersonaKey =
  | "platform"
  | "org_a_admin"
  | "org_b_admin"
  | "shared_org_a"
  | "shared_org_b"
  | "independent"
  | "nonadmin"

export type Persona = {
  sub: string
  email: string
  org_id: string | null
  token: string
}

/** Written by global setup from the service persona catalog; git-ignored. */
export const PERSONAS_FILE = path.join(ADMIN_WEB_DIR, "e2e", ".auth", "personas.json")

const DEV_SESSION_KEY = "usm.dev.session"

let cache: Record<PersonaKey, Persona> | null = null

export function persona(key: PersonaKey): Persona {
  cache ??= JSON.parse(readFileSync(PERSONAS_FILE, "utf8")) as Record<PersonaKey, Persona>
  const found = cache[key]
  if (!found) {
    throw new Error(`Persona ${key} is missing from ${PERSONAS_FILE}`)
  }
  return found
}

/** DevAuth sign-in: store the minted token where the SPA session reads it. */
export async function signInAs(page: Page, key: PersonaKey, target = "/"): Promise<void> {
  const { token } = persona(key)
  await page.goto("/login")
  await page.evaluate(
    ([storageKey, value]) => sessionStorage.setItem(storageKey, value),
    [DEV_SESSION_KEY, token] as const,
  )
  await page.goto(target)
}

export type ApiCall = { method: string; path: string; status: number }

/** Records browser calls to `/v1/admin/*` and `/v1/platform/*`, preflights excluded. */
export function trackApiCalls(page: Page) {
  const calls: ApiCall[] = []
  page.on("response", (response) => {
    const url = new URL(response.url())
    const method = response.request().method()
    if (url.origin !== API_BASE || method === "OPTIONS") {
      return
    }
    if (!/^\/v1\/(admin|platform)\//.test(url.pathname)) {
      return
    }
    calls.push({ method, path: `${url.pathname}${url.search}`, status: response.status() })
  })
  return {
    calls,
    platform: () => calls.filter((call) => call.path.startsWith("/v1/platform/")),
    /** Successful responses that carry member or organization data. */
    dataResponses: () =>
      calls.filter(
        (call) =>
          call.status < 400 &&
          !call.path.startsWith("/v1/admin/session") &&
          !call.path.startsWith("/v1/admin/ping"),
      ),
  }
}

/** Direct API call as a persona, for setup and restore steps outside the UI. */
export function apiAs(
  request: APIRequestContext,
  key: PersonaKey,
  method: string,
  apiPath: string,
  data?: unknown,
): Promise<APIResponse> {
  return request.fetch(`${API_BASE}${apiPath}`, {
    method,
    headers: { Authorization: `Bearer ${persona(key).token}` },
    data,
  })
}

export function userPath(userId: string, organizationId: string): string {
  return `/users/${encodeURIComponent(userId)}?org=${encodeURIComponent(organizationId)}`
}

export function personPath(userId: string): string {
  return `/people/${encodeURIComponent(userId)}`
}

export function uniqueSuffix(): string {
  return `${Date.now().toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`
}
