/** Shared focused polling — soft fallback when SSE is briefly disconnected. */

import { isDocumentVisible } from '@/utils/liveInvalidateGate'

/**
 * Poll interval while the browser tab is focused / visible (SSE is primary).
 * Kept long on purpose: under multi-user LAN load, short polls × many tabs
 * overwhelm Preferences board / Workload generate.
 */
export const LIVE_REFETCH_MS = 90_000

/**
 * React Query refetchInterval that pauses when the document is hidden.
 * Cross-machine edits primarily arrive via SSE (`liveSync.ts`); this interval
 * is a safety net if the EventSource drops. Background tabs must not multiply
 * poll traffic by tab count.
 */
export function focusedRefetchInterval(
  ms: number = LIVE_REFETCH_MS,
): number | false {
  if (!isDocumentVisible()) {
    return false
  }
  return ms
}
