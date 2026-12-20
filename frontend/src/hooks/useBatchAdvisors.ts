import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  batchAdvisorsApi,
  type BatchAdvisor,
  type BatchAdvisorListParams,
  type BatchAdvisorPayload,
} from '@/services'

export const batchAdvisorsQueryKey = ['batch-advisors'] as const

export function batchAdvisorListKey(params: BatchAdvisorListParams) {
  return [...batchAdvisorsQueryKey, 'list', params] as const
}

export function useBatchAdvisorsList(
  params: BatchAdvisorListParams,
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: batchAdvisorListKey(params),
    queryFn: () => batchAdvisorsApi.list(params),
    placeholderData: (previous) => previous,
    enabled: options?.enabled ?? true,
  })
}

export function useCreateBatchAdvisor() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: BatchAdvisorPayload) => batchAdvisorsApi.create(payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: batchAdvisorsQueryKey })
    },
  })
}

export function useUpdateBatchAdvisor() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: number
      payload: BatchAdvisorPayload
    }) => batchAdvisorsApi.update(id, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: batchAdvisorsQueryKey })
    },
  })
}

export function useDeleteBatchAdvisor() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (row: BatchAdvisor) => batchAdvisorsApi.remove(row.id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: batchAdvisorsQueryKey })
    },
  })
}
