import path from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig, loadEnv } from "vite"

function spaAuthMode(mode: string, env: Record<string, string>): string {
  const explicit = (env.VITE_AUTH_MODE ?? "").trim().toLowerCase()
  if (explicit === "dev" || explicit === "auth0") {
    return explicit
  }
  // Production builds default to Auth0. Local Vite dev may follow AUTH_MODE.
  if (mode === "development" && (env.AUTH_MODE ?? "").trim().toLowerCase() === "dev") {
    return "dev"
  }
  return "auth0"
}

// Port 5173 is reserved for MUL, so admin-web uses 5174.
export default defineConfig(({ command, mode }) => {
  const repoRoot = path.resolve(import.meta.dirname, "../..")
  // Load public SPA settings from the ignored repo-root .env.
  // Never expose DEV_JWT_SECRET, client secrets, or Google secrets.
  const env = loadEnv(mode, repoRoot, "")
  const apiPort = (env.API_PORT ?? "8100").trim() || "8100"
  const configuredApiBase = (env.VITE_API_BASE_URL ?? "").trim()
  const configuredApiHost = configuredApiBase ? new URL(configuredApiBase).hostname : ""
  // Production must not bake a visitor-localhost API URL into the bundle.
  if (
    command === "build" &&
    (!configuredApiBase || configuredApiHost === "localhost" || configuredApiHost === "127.0.0.1" || configuredApiHost === "::1")
  ) {
    throw new Error(
      "VITE_API_BASE_URL must be set to the hosted production API origin.",
    )
  }
  const apiBase = configuredApiBase || `http://127.0.0.1:${apiPort}`
  const authMode = spaAuthMode(mode, env)
  const exposeDevTokens = authMode === "dev"

  return {
    appType: "spa",
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        "@": path.resolve(import.meta.dirname, "./src"),
      },
    },
    define: {
      "import.meta.env.VITE_AUTH_MODE": JSON.stringify(authMode),
      "import.meta.env.VITE_AUTH0_DOMAIN": JSON.stringify(env.AUTH0_DOMAIN ?? ""),
      "import.meta.env.VITE_AUTH0_USM_CLIENT_ID": JSON.stringify(
        env.AUTH0_USM_CLIENT_ID ?? "",
      ),
      "import.meta.env.VITE_AUTH0_AUDIENCE": JSON.stringify(env.AUTH0_AUDIENCE ?? ""),
      "import.meta.env.VITE_API_BASE_URL": JSON.stringify(apiBase),
      "import.meta.env.VITE_DEV_ADMIN_TOKEN": JSON.stringify(
        exposeDevTokens ? (env.DEV_ADMIN_TOKEN ?? "") : "",
      ),
      "import.meta.env.VITE_DEV_VIEWER_TOKEN": JSON.stringify(
        exposeDevTokens ? (env.DEV_VIEWER_TOKEN ?? "") : "",
      ),
      "import.meta.env.VITE_DEV_PLATFORM_TOKEN": JSON.stringify(
        exposeDevTokens ? (env.DEV_PLATFORM_TOKEN ?? "") : "",
      ),
    },
    server: { port: 5174, strictPort: true },
    preview: { port: 5174, strictPort: true },
  }
})
