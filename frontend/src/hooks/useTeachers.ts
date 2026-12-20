import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  teachersApi,
  type Teacher,
  type TeacherCreatePayload,
  type TeacherListParams,
  type TeacherUpdatePayload,
} from '@/services'
import { focusedRefetchInterval } from '@/utils/livePolling'

export const teachersQueryKey = ['teachers'] as const

export function teacherListKey(params: TeacherListParams) {
  return [...teachersQueryKey, 'list', params] as const
}

export function useTeachersList(
  params: TeacherListParams,
  options?: { enabled?: boolean },
) {
  return useQuery({
    queryKey: teacherListKey(params),
    queryFn: () => teachersApi.list(params),
    placeholderData: (previous) => previous,
    enabled: options?.enabled ?? true,
    staleTime: 60_000,
    refetchInterval: () => focusedRefetchInterval(),
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: false,
  })
}

export function useCreateTeacher() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: TeacherCreatePayload) => teachersApi.create(payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: teachersQueryKey })
    },
  })
}

export function useUpdateTeacher() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: number
      payload: TeacherUpdatePayload
    }) => teachersApi.update(id, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: teachersQueryKey })
    },
  })
}

export function useDeleteTeacher() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (teacher: Teacher) => teachersApi.remove(teacher.id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: teachersQueryKey })
    },
  })
}
