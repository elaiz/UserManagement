import { execFileSync } from "node:child_process"
import { SERVICE_DIR, readEnvExample } from "./support/env"
import { PERSONAS_FILE } from "./support/personas"

/**
 * Mint persona tokens with the service's own Python 3.13 environment. Never
 * use a global `python` or `py -3`, which may be the Microsoft Store alias.
 */
export default function globalSetup(): void {
  const secret = readEnvExample().DEV_JWT_SECRET ?? ""
  execFileSync(
    "uv",
    [
      "run",
      "python",
      "-m",
      "user_admin_service.adapters.devauth.fixtures",
      "--out",
      PERSONAS_FILE,
    ],
    {
      cwd: SERVICE_DIR,
      stdio: "inherit",
      env: { ...process.env, DEV_JWT_SECRET: secret },
    },
  )
}
