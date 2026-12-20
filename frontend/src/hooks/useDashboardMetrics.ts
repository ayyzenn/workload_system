import { useQuery } from '@tanstack/react-query'
import {
  departmentsApi,
  preferencesApi,
  teachersApi,
  workloadApi,
} from '@/services'

/** Lightweight counts pulled from existing paginated list endpoints (limit: 1, read `total`). */
export function useTeacherCount() {
  return useQuery({
    queryKey: ['dashboard', 'teachers', 'count'],
    queryFn: () => teachersApi.list({ limit: 1 }),
    select: (data) => data.total,
    staleTime: 30_000,
  })
}

export function useDepartmentCount() {
  return useQuery({
    queryKey: ['dashboard', 'departments', 'count'],
    queryFn: () => departmentsApi.list({ limit: 1 }),
    select: (data) => data.total,
    staleTime: 30_000,
  })
}

export function usePreferenceCount(termId: number | null) {
  return useQuery({
    queryKey: ['dashboard', 'preferences', 'count', termId],
    queryFn: () => preferencesApi.list({ limit: 1, term_id: termId ?? undefined }),
    select: (data) => data.total,
    staleTime: 30_000,
  })
}

export function useDashboardWorkloadSummary(termId: number | null) {
  return useQuery({
    queryKey: ['dashboard', 'workload', 'summary', termId],
    queryFn: () => workloadApi.summary(termId as number),
    enabled: termId != null,
    staleTime: 30_000,
  })
}

export function useDashboardUnassignedCount(termId: number | null) {
  return useQuery({
    queryKey: ['dashboard', 'unassigned-count', termId],
    queryFn: () => workloadApi.unassignedCount(termId as number),
    select: (data) => data.unassigned_offering_count,
    enabled: termId != null,
    staleTime: 30_000,
    refetchOnWindowFocus: false,
  })
}
