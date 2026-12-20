import { useMutation, useQuery } from '@tanstack/react-query'
import { workloadApi } from '@/services'
import { focusedRefetchInterval } from '@/utils/livePolling'

export const workloadGenerateKey = (termId: number | null, maxSlots = 5) =>
  ['workload', 'generate', termId, maxSlots] as const

/** Generate is expensive; keep one cache entry per term and rely on SSE/invalidation. */
const WORKLOAD_STALE_MS = 60_000

export function useWorkloadGenerate(termId: number | null, maxSlots = 5) {
  return useQuery({
    queryKey: workloadGenerateKey(termId, maxSlots),
    queryFn: () => workloadApi.generate(termId as number, maxSlots),
    enabled: termId != null && termId > 0,
    staleTime: WORKLOAD_STALE_MS,
    // Soft safety net only — preference edits invalidate via live sync / cross-tab.
    refetchInterval: () => focusedRefetchInterval(WORKLOAD_STALE_MS),
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: false,
  })
}

export function useExportWorkloadExcel() {
  return useMutation({
    mutationFn: ({
      termId,
      maxSlots,
      departmentCode,
    }: {
      termId: number
      maxSlots?: number
      departmentCode?: string | null
    }) =>
      workloadApi.exportExcel(termId, {
        maxSlots: maxSlots ?? 5,
        departmentCode,
      }),
  })
}
