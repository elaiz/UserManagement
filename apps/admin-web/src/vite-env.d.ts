/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_AUTH_MODE: string
  readonly VITE_AUTH0_DOMAIN: string
  readonly VITE_AUTH0_USM_CLIENT_ID: string
  readonly VITE_AUTH0_AUDIENCE: string
  readonly VITE_API_BASE_URL: string
  readonly VITE_DEV_ADMIN_TOKEN: string
  readonly VITE_DEV_VIEWER_TOKEN: string
  readonly VITE_DEV_PLATFORM_TOKEN: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
