import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  departmentsApi,
  type Department,
  type DepartmentListParams,
  type DepartmentPayload,
} from '@/services'

export const departmentsQueryKey = ['departments'] as const

export function departmentListKey(params: DepartmentListParams) {
  return [...departmentsQueryKey, 'list', params] as const
}

export function useDepartmentsList(params: DepartmentListParams) {
  return useQuery({
    queryKey: departmentListKey(params),
    queryFn: () => departmentsApi.list(params),
    placeholderData: (previous) => previous,
  })
}

export function useCreateDepartment() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: DepartmentPayload) => departmentsApi.create(payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: departmentsQueryKey })
    },
  })
}

export function useUpdateDepartment() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: number
      payload: DepartmentPayload
    }) => departmentsApi.update(id, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: departmentsQueryKey })
    },
  })
}

export function useDeleteDepartment() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (department: Department) => departmentsApi.remove(department.id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: departmentsQueryKey })
    },
  })
}
