import axios from 'axios'
import { toApiError } from '@/services/errors'
import { DEFAULT_API_TIMEOUT_MS } from '@/services/timeouts'
import { clearStoredClientName } from '@/utils/clientIdentity'

/**
 * Resolve the API base URL for Axios / EventSource.
 *
 * Modes:
 * - Empty / "same-origin": call `/api/...` on the current page host
 *   (Docker nginx proxies `/api` → backend). Works for localhost AND LAN IP.
 * - Absolute URL in env (local `run.py` / Vite): use it, but if a colleague
 *   opened the UI via LAN IP, rewrite localhost/127.0.0.1 → that LAN host:8000.
 */
function resolveApiBaseUrl(): string {
  const raw = (import.meta.env.VITE_API_BASE_URL ?? '').trim()
  const fromEnv = raw.replace(/\/$/, '')
  const sameOrigin =
    fromEnv === '' || fromEnv === '/' || fromEnv.toLowerCase() === 'same-origin'

  if (typeof window !== 'undefined') {
    const host = window.location.hostname
    const onLanHost =
      Boolean(host) && host !== 'localhost' && host !== '127.0.0.1'

    if (sameOrigin) {
      // Docker / proxied UI: relative URLs stay on whatever host they opened.
      return ''
    }

    if (onLanHost) {
      try {
        const envUrl = new URL(fromEnv)
        if (
          envUrl.hostname === 'localhost' ||
          envUrl.hostname === '127.0.0.1'
        ) {
          envUrl.hostname = host
          return envUrl.origin
        }
      } catch {
        return `http://${host}:8000`
      }
      return `http://${host}:8000`
    }
  }

  if (sameOrigin) {
    return ''
  }
  return fromEnv || 'http://127.0.0.1:8000'
}

const baseURL = resolveApiBaseUrl()

// Settings no longer collects a device name; clear any leftover localStorage
// so audit attribution stays IP-only.
clearStoredClientName()

/**
 * Shared Axios instance for all FastAPI calls.
 * Import resource modules from `@/services` instead of calling axios directly.
 */
export const apiClient = axios.create({
  baseURL,
  timeout: DEFAULT_API_TIMEOUT_MS,
  headers: {
    Accept: 'application/json',
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (axios.isAxiosError(error) && error.response?.data instanceof Blob) {
      try {
        const text = await error.response.data.text()
        error.response.data = JSON.parse(text) as unknown
      } catch {
        // Leave opaque blob errors for toApiError fallback messaging.
      }
    }
    return Promise.reject(toApiError(error))
  },
)

export function getApiBaseUrl(): string {
  return baseURL
}
