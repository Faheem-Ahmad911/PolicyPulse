/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** "true" to use the built-in mock API instead of the backend */
  readonly VITE_USE_MOCK?: string
  /** Backend origin; empty means same origin (production behind NGINX) */
  readonly VITE_API_BASE?: string
  /** Dev-server proxy target for /api (default http://localhost:8000) */
  readonly VITE_PROXY_TARGET?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
