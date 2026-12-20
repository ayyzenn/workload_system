/** Helpers for audit actor labels (legacy device names + LAN-* noise). */

export const FWMS_CLIENT_NAME_KEY = 'fwms.clientName'

/** Placeholder only — never treated as a real audit device label. */
export const DEFAULT_CLIENT_NAME = 'This device'

function sanitizeClientName(value: string): string {
  return value.trim().replace(/\s+/g, ' ').slice(0, 120)
}

/** Auto-generated / placeholder names that should not appear in Audit. */
export function isGenericClientName(value: string): boolean {
  const cleaned = sanitizeClientName(value)
  if (!cleaned) {
    return true
  }
  if (cleaned.toLowerCase() === DEFAULT_CLIENT_NAME.toLowerCase()) {
    return true
  }
  // Legacy default was LAN-{API host IP} when opening the UI via LAN.
  if (/^LAN-\d{1,3}(?:\.\d{1,3}){3}$/i.test(cleaned)) {
    return true
  }
  return false
}

/** Drop any leftover Settings device-name value so new events stay IP-only. */
export function clearStoredClientName(): void {
  if (typeof window === 'undefined') {
    return
  }
  try {
    window.localStorage.removeItem(FWMS_CLIENT_NAME_KEY)
  } catch {
    // Ignore quota / private-mode failures.
  }
}
