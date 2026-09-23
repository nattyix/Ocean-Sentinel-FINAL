/**
 * Typed access to build-time environment variables.
 * Vite only exposes variables prefixed with VITE_ to client code.
 */

interface AppEnv {
  apiBaseUrl: string
  environment: 'development' | 'staging' | 'production'
}

function readEnv(): AppEnv {
  const apiBaseUrl = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
  const environment = (import.meta.env.VITE_APP_ENV as AppEnv['environment']) ?? 'development'

  return { apiBaseUrl, environment }
}

export const env = readEnv()
