import { useQuery } from '@tanstack/react-query'
import { auditApi, type AuditListParams } from '@/services'
import { focusedRefetchInterval } from '@/utils/livePolling'

export const auditQueryKey = ['audit'] as const

export function auditListKey(params: AuditListParams) {
  return [...auditQueryKey, 'list', params] as const
}

/** Quiet backup while the Audit page is focused; SSE invalidate remains primary. */
const AUDIT_REFETCH_MS = 60_000

export function useAuditList(params: AuditListParams) {
  return useQuery({
    queryKey: auditListKey(params),
    queryFn: () => auditApi.list(params),
    // Keep prior page/search results visible during refetch (no empty flash).
    placeholderData: (previous) => previous,
    staleTime: 30_000,
    refetchInterval: () => focusedRefetchInterval(AUDIT_REFETCH_MS),
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: false,
  })
}
