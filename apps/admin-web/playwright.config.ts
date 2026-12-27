import { defineConfig, devices } from "@playwright/test"
import {
  ADMIN_WEB_DIR,
  API_BASE,
  API_PORT,
  SERVICE_DIR,
  SPA_BASE,
  SPA_PORT,
  readEnvExample,
} from "./e2e/support/env"

const envExample = readEnvExample()
const spaOrigins = [`http://localhost:${SPA_PORT}`, `http://127.0.0.1:${SPA_PORT}`].join(",")

// USM-33 mixed-account journeys. DevAuth only: no Auth0 tenant or Google
// account is needed, and the API state is in memory, so tests run serially.
export default defineConfig({
  testDir: "e2e",
  testMatch: /.*\.e2e\.ts$/,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  forbidOnly: Boolean(process.env.CI),
  reporter: [["list"], ["html", { open: "never" }]],
  globalSetup: "./e2e/global-setup.ts",
  use: {
    baseURL: SPA_BASE,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      name: "api",
      command: "uv run user-admin-service",
      cwd: SERVICE_DIR,
      url: `${API_BASE}/v1/health`,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        AUTH_MODE: "dev",
        DEV_SEED_PROFILE: "mixed",
        API_PORT: String(API_PORT),
        CORS_ORIGINS: spaOrigins,
        AUTH0_DOMAIN: "",
        AUTH0_PLATFORM_SUBJECT: "",
        DEV_JWT_SECRET: envExample.DEV_JWT_SECRET ?? "",
      },
    },
    {
      name: "spa",
      // --bypass-lock: Vite otherwise refuses to start while a 5174 dev server runs.
      command: `npm run dev -- --port ${SPA_PORT} --strictPort --bypass-lock`,
      cwd: ADMIN_WEB_DIR,
      url: SPA_BASE,
      reuseExistingServer: false,
      timeout: 120_000,
      env: {
        AUTH_MODE: "dev",
        VITE_AUTH_MODE: "dev",
        VITE_API_BASE_URL: API_BASE,
        AUTH0_DOMAIN: "",
        AUTH0_USM_CLIENT_ID: "",
        DEV_ADMIN_TOKEN: envExample.DEV_ADMIN_TOKEN ?? "",
        DEV_VIEWER_TOKEN: envExample.DEV_VIEWER_TOKEN ?? "",
        DEV_PLATFORM_TOKEN: envExample.DEV_PLATFORM_TOKEN ?? "",
      },
    },
  ],
})
