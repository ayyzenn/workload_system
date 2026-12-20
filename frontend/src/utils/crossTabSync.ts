/**
 * Near-instant same-origin cross-tab sync for React Query.
 * Prefer BroadcastChannel; fall back to localStorage storage events.
 * Receivers invalidate only — they do not re-broadcast (no loops).
 *
 * Prefer narrow key lists. Full CROSS_TAB_DOMAIN_KEYS is for rare wholesale
 * resets (e.g. Settings wipe). Day-to-day sync should use SSE path keys and/or
 * mutation meta.crossTabInvalidate — broadcasting every domain to every tab
 * causes a refetch stampede.
 */

export type QueryKeyPrefix = readonly unknown[]

/** Domain roots used when a mutation does not specify narrower keys. */
export const CROSS_TAB_DOMAIN_KEYS: readonly QueryKeyPrefix[] = [
  ['preferences'],
  ['workload'],
  ['dashboard'],
  ['teachers'],
  ['courses'],
  ['programs'],
  ['batches'],
  ['sections'],
  ['course-type-tags'],
  ['terms'],
  ['batch-advisors'],
  ['electives'],
  ['departments'],
  ['ranks'],
  ['audit'],
] as const

const CHANNEL_NAME = 'fwms-query-sync'
const STORAGE_KEY = 'fwms-query-sync'

type InvalidateMessage = {
  type: 'invalidate'
  keys: unknown[][]
  t: number
}

let channel: BroadcastChannel | null | undefined

function getBroadcastChannel(): BroadcastChannel | null {
  if (channel !== undefined) {
    return channel
  }
  if (typeof BroadcastChannel === 'undefined') {
    channel = null
    return null
  }
  try {
    channel = new BroadcastChannel(CHANNEL_NAME)
  } catch {
    channel = null
  }
  return channel
}

function isInvalidateMessage(value: unknown): value is InvalidateMessage {
  if (!value || typeof value !== 'object') {
    return false
  }
  const msg = value as Partial<InvalidateMessage>
  return msg.type === 'invalidate' && Array.isArray(msg.keys)
}

/**
 * Notify other same-origin tabs to invalidate the given query key prefixes.
 * No-op in the sending tab for BroadcastChannel / storage events.
 */
export function broadcastInvalidate(
  keys: readonly QueryKeyPrefix[] = CROSS_TAB_DOMAIN_KEYS,
): void {
  if (typeof window === 'undefined' || keys.length === 0) {
    return
  }

  const message: InvalidateMessage = {
    type: 'invalidate',
    keys: keys.map((key) => [...key]),
    t: Date.now(),
  }

  const bc = getBroadcastChannel()
  if (bc) {
    bc.postMessage(message)
    return
  }

  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(message))
  } catch {
    // Private mode / quota — sync simply unavailable.
  }
}

/** Subscribe to cross-tab invalidation. Handler must not call broadcastInvalidate. */
export function subscribeCrossTabInvalidate(
  onInvalidate: (keys: readonly QueryKeyPrefix[]) => void,
): () => void {
  if (typeof window === 'undefined') {
    return () => {}
  }

  const handle = (data: unknown) => {
    if (!isInvalidateMessage(data) || data.keys.length === 0) {
      return
    }
    onInvalidate(data.keys)
  }

  const bc = getBroadcastChannel()
  if (bc) {
    const onMessage = (event: MessageEvent) => handle(event.data)
    bc.addEventListener('message', onMessage)
    return () => bc.removeEventListener('message', onMessage)
  }

  const onStorage = (event: StorageEvent) => {
    if (event.key !== STORAGE_KEY || event.newValue == null) {
      return
    }
    try {
      handle(JSON.parse(event.newValue) as unknown)
    } catch {
      // ignore malformed payloads
    }
  }
  window.addEventListener('storage', onStorage)
  return () => window.removeEventListener('storage', onStorage)
}
