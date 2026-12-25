import { StrictMode } from "react"
import { createRoot } from "react-dom/client"
import { BrowserRouter } from "react-router-dom"
import { Auth0Provider } from "@auth0/auth0-react"
import "./index.css"
import App from "./App.tsx"
import {
  isDevAuthSpa,
  readAuth0PublicConfig,
  spaCallbackUrl,
} from "./auth0-config.ts"
import { Auth0SessionProvider, DevAuthSessionProvider } from "./auth/session.tsx"

const root = createRoot(document.getElementById("root")!)
const config = readAuth0PublicConfig()
const devAuth = isDevAuthSpa()

if (devAuth) {
  root.render(
    <StrictMode>
      <BrowserRouter>
        <DevAuthSessionProvider>
          <App />
        </DevAuthSessionProvider>
      </BrowserRouter>
    </StrictMode>,
  )
} else if (!config) {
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
        onRedirectCallback={(appState) => {
          const returnTo =
            typeof appState?.returnTo === "string" ? appState.returnTo : "/users"
          window.location.replace(returnTo)
        }}
      >
        <BrowserRouter>
          <Auth0SessionProvider>
            <App />
          </Auth0SessionProvider>
        </BrowserRouter>
      </Auth0Provider>
    </StrictMode>,
  )
}
