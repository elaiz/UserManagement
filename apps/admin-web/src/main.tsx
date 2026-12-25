import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { Auth0Provider } from "@auth0/auth0-react"
import "./index.css"
import App from "./App.tsx"
import { readAuth0PublicConfig, spaCallbackUrl } from "./auth0-config.ts"

const root = createRoot(document.getElementById("root")!)
const config = readAuth0PublicConfig()

if (!config) {
  root.render(
    <StrictMode>
      <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background px-6 text-center">
        <h1 className="text-4xl font-bold tracking-tight">UserManagement</h1>
        <p className="max-w-md text-sm text-muted-foreground">
          Auth0 public settings are missing. Set AUTH0_DOMAIN, AUTH0_USM_CLIENT_ID,
          and AUTH0_AUDIENCE in the ignored repo-root .env, then restart the SPA.
        </p>
      </main>
    </StrictMode>,
  )
} else {
  root.render(
    <StrictMode>
      <Auth0Provider
        domain={config.domain}
        clientId={config.clientId}
        cacheLocation="localstorage"
        authorizationParams={{
          redirect_uri: spaCallbackUrl(),
          audience: config.audience,
        }}
        onRedirectCallback={() => {
          window.location.replace("/")
        }}
      >
        <App />
      </Auth0Provider>
    </StrictMode>,
  )
}
