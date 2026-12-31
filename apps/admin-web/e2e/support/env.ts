import { readFileSync } from "node:fs"
import path from "node:path"

// Dedicated ports so a running 5174/8100 dev stack is never mutated.
export const API_PORT = Number(process.env.USM_E2E_API_PORT || 8110)
export const SPA_PORT = Number(process.env.USM_E2E_SPA_PORT || 5184)
export const API_BASE = `http://127.0.0.1:${API_PORT}`
export const SPA_BASE = `http://localhost:${SPA_PORT}`

export const ADMIN_WEB_DIR = path.resolve(import.meta.dirname, "../..")
export const REPO_ROOT = path.resolve(ADMIN_WEB_DIR, "../..")
export const SERVICE_DIR = path.join(REPO_ROOT, "services", "user-admin-service")

/**
 * Documented DevAuth values from the committed `.env.example`, so the suite
 * runs without a local `.env` and never picks up Auth0 settings from one.
 */
export function readEnvExample(): Record<string, string> {
  const text = readFileSync(path.join(REPO_ROOT, ".env.example"), "utf8")
  const values: Record<string, string> = {}
  for (const line of text.split(/\r?\n/)) {
    const match = /^([A-Z0-9_]+)=(.*)$/.exec(line.trim())
    if (match) {
      values[match[1]] = match[2].trim()
    }
  }
  return values
}
