/**
 * Coalesce live / cross-tab invalidations and defer them while the tab is hidden.
 * Prevents N-tab × M-query refetch stampedes when background tabs still have
 * active React Query observers (Preferences board, Workload, etc.).
 */

import type { QueryKeyPrefix } from '@/utils/crossTabSync'

const DEFAULT_DEBOUNCE_MS = 750
/** Skip catch-up refetch after very brief hide (alt-tab flicker). */
const CATCH_UP_MIN_HIDDEN_MS = 1_000

function keyId(key: QueryKeyPrefix): string {
  return JSON.stringify(key)
}

export type InvalidateSchedulerOptions = {
  debounceMs?: number
  /**
   * Called when the tab becomes visible and no keys were queued while hidden
   * (e.g. SSE was paused). Use to refresh active queries once.
   */
  onVisibleCatchUp?: () => void
}

export type InvalidateScheduler = {
  enqueue: (keys: readonly QueryKeyPrefix[]) => void
  dispose: () => void
}

/**
 * Merge rapid invalidate bursts, skip network/CPU work while hidden, and flush
 * once when the tab becomes visible again.
 */
export function createInvalidateScheduler(
  applyKeys: (keys: readonly QueryKeyPrefix[]) => void,
  options: InvalidateSchedulerOptions = {},
): InvalidateScheduler {
  const debounceMs = options.debounceMs ?? DEFAULT_DEBOUNCE_MS
  const pending = new Map<string, QueryKeyPrefix>()
  let timer: ReturnType<typeof setTimeout> | null = null
  let hiddenAt: number | null = null

  const clearTimer = () => {
    if (timer != null) {
      clearTimeout(timer)
      timer = null
    }
  }

  const flush = () => {
    timer = null
    if (pending.size === 0) {
      return
    }
    if (typeof document !== 'undefined' && document.visibilityState === 'hidden') {
      return
    }
    const keys = [...pending.values()]
    pending.clear()
    applyKeys(keys)
  }

  const scheduleFlush = () => {
    if (typeof document !== 'undefined' && document.visibilityState === 'hidden') {
      clearTimer()
      return
    }
    clearTimer()
    timer = setTimeout(flush, debounceMs)
  }

  const enqueue = (keys: readonly QueryKeyPrefix[]) => {
    if (keys.length === 0) {
      return
    }
    for (const key of keys) {
      pending.set(keyId(key), key)
    }
    scheduleFlush()
  }

  const onVisibility = () => {
    if (typeof document === 'undefined') {
      return
    }
    if (document.visibilityState === 'hidden') {
      hiddenAt = Date.now()
      clearTimer()
      return
    }
    if (hiddenAt == null) {
      return
    }
    const hiddenFor = Date.now() - hiddenAt
    hiddenAt = null
    if (pending.size > 0) {
      scheduleFlush()
      return
    }
    if (hiddenFor < CATCH_UP_MIN_HIDDEN_MS) {
      return
    }
    // No queued keys (SSE likely paused while hidden) — one active-query catch-up.
    options.onVisibleCatchUp?.()
  }

  if (typeof document !== 'undefined') {
    document.addEventListener('visibilitychange', onVisibility)
  }

  return {
    enqueue,
    dispose: () => {
      clearTimer()
      if (typeof document !== 'undefined') {
        document.removeEventListener('visibilitychange', onVisibility)
      }
      pending.clear()
    },
  }
}

/** True when this document is focused / visible (safe for SSR). */
export function isDocumentVisible(): boolean {
  return typeof document === 'undefined' || document.visibilityState !== 'hidden'
}
