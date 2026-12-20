/**
 * LAN-wide live invalidate via Server-Sent Events.
 * Complements same-origin BroadcastChannel (crossTabSync) for multi-machine sync.
 *
 * While the tab is hidden, the EventSource is closed so N background tabs do not
 * hold SSE connections or process events. On focus, the socket reconnects; any
 * missed invalidates are covered by the invalidate scheduler's visible catch-up.
 */

import { getApiBaseUrl } from '@/services/client'
import {
  CROSS_TAB_DOMAIN_KEYS,
  type QueryKeyPrefix,
} from '@/utils/crossTabSync'
import { isDocumentVisible } from '@/utils/liveInvalidateGate'

type LiveMessage = {
  type: string
  keys?: unknown[][]
}

function isLiveInvalidate(value: unknown): value is LiveMessage & { keys: unknown[][] } {
  if (!value || typeof value !== 'object') {
    return false
  }
  const msg = value as LiveMessage
  return msg.type === 'invalidate' && Array.isArray(msg.keys)
}

/**
 * Subscribe to API SSE invalidate events.
 * Returns an unsubscribe function. Auto-reconnects with backoff while the tab is open.
 */
export function subscribeLiveInvalidate(
  onInvalidate: (keys: readonly QueryKeyPrefix[]) => void,
): () => void {
  if (typeof window === 'undefined' || typeof EventSource === 'undefined') {
    return () => {}
  }

  let closed = false
  let source: EventSource | null = null
  let retryTimer: ReturnType<typeof setTimeout> | null = null
  let attempt = 0

  const clearRetry = () => {
    if (retryTimer != null) {
      clearTimeout(retryTimer)
      retryTimer = null
    }
  }

  const connect = () => {
    if (closed || !isDocumentVisible()) {
      return
    }
    clearRetry()
    if (source) {
      source.close()
      source = null
    }
    const url = `${getApiBaseUrl()}/api/v1/live/events`
    source = new EventSource(url)

    source.onopen = () => {
      attempt = 0
    }

    source.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data) as unknown
        if (!isLiveInvalidate(data) || data.keys.length === 0) {
          return
        }
        // Hidden tabs should not be connected; still guard against races.
        if (!isDocumentVisible()) {
          return
        }
        onInvalidate(data.keys as QueryKeyPrefix[])
      } catch {
        // Ignore malformed payloads / connected handshake.
      }
    }

    source.onerror = () => {
      source?.close()
      source = null
      if (closed || !isDocumentVisible()) {
        return
      }
      // Exponential backoff capped at ~15s — polling remains as a safety net.
      const delay = Math.min(15_000, 1_000 * 2 ** Math.min(attempt, 4))
      attempt += 1
      retryTimer = setTimeout(connect, delay)
    }
  }

  const disconnect = () => {
    clearRetry()
    source?.close()
    source = null
  }

  const onVisibility = () => {
    if (closed) {
      return
    }
    if (!isDocumentVisible()) {
      disconnect()
      return
    }
    connect()
  }

  if (isDocumentVisible()) {
    connect()
  }
  document.addEventListener('visibilitychange', onVisibility)

  return () => {
    closed = true
    document.removeEventListener('visibilitychange', onVisibility)
    disconnect()
  }
}

/** Default keys when the server omits a narrow list (should not normally happen). */
export const LIVE_FALLBACK_KEYS = CROSS_TAB_DOMAIN_KEYS
