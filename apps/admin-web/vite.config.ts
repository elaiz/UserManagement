import path from "node:path"
import tailwindcss from "@tailwindcss/vite"
import react from "@vitejs/plugin-react"
import { defineConfig, loadEnv } from "vite"

// Port 5173 is reserved for MUL, so admin-web uses 5174.
export default defineConfig(({ mode }) => {
  const repoRoot = path.resolve(import.meta.dirname, "../..")
  // Load public Auth0 SPA settings from the ignored repo-root .env.
  // Only domain, USM client id, and audience are exposed to the browser.
  const env = loadEnv(mode, repoRoot, "")

  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: {
        "@": path.resolve(import.meta.dirname, "./src"),
      },
    },
    define: {
      "import.meta.env.VITE_AUTH0_DOMAIN": JSON.stringify(env.AUTH0_DOMAIN ?? ""),
      "import.meta.env.VITE_AUTH0_USM_CLIENT_ID": JSON.stringify(
        env.AUTH0_USM_CLIENT_ID ?? "",
      ),
      "import.meta.env.VITE_AUTH0_AUDIENCE": JSON.stringify(env.AUTH0_AUDIENCE ?? ""),
    },
    server: { port: 5174, strictPort: true },
    preview: { port: 5174, strictPort: true },
  }
})
