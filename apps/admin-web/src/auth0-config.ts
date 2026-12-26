export type Auth0PublicConfig = {
  domain: string
  clientId: string
  audience: string
}

export function readAuth0PublicConfig(): Auth0PublicConfig | null {
  const domain = (import.meta.env.VITE_AUTH0_DOMAIN ?? "").trim()
  const clientId = (import.meta.env.VITE_AUTH0_USM_CLIENT_ID ?? "").trim()
  const audience = (import.meta.env.VITE_AUTH0_AUDIENCE ?? "").trim()

  if (!domain || !clientId || !audience) {
    return null
  }

  return { domain, clientId, audience }
}

export function spaAuthMode(): "dev" | "auth0" {
  const mode = (import.meta.env.VITE_AUTH_MODE ?? "").trim().toLowerCase()
  return mode === "dev" ? "dev" : "auth0"
}

export function isDevAuthSpa(): boolean {
  return spaAuthMode() === "dev"
}

export function apiBaseUrl(): string {
  const configured = (import.meta.env.VITE_API_BASE_URL ?? "").trim()
  if (configured) {
    return configured.replace(/\/$/, "")
  }
  if (import.meta.env.DEV) {
    return "http://127.0.0.1:8100"
  }
  throw new Error("VITE_API_BASE_URL is required in production")
}

export function spaOrigin(): string {
  return window.location.origin
}

export function spaCallbackUrl(): string {
  return `${spaOrigin()}/callback`
}

export type DevAuthFixture = "admin" | "platform" | "viewer"

export function readDevAuthToken(fixture: DevAuthFixture): string {
  if (fixture === "admin") {
    return (import.meta.env.VITE_DEV_ADMIN_TOKEN ?? "").trim()
  }
  if (fixture === "platform") {
    return (import.meta.env.VITE_DEV_PLATFORM_TOKEN ?? "").trim()
  }
  return (import.meta.env.VITE_DEV_VIEWER_TOKEN ?? "").trim()
}
