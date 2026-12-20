import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  coursesApi,
  type Course,
  type CourseListParams,
  type CoursePayload,
  type CourseUpdatePayload,
} from '@/services'

export const coursesQueryKey = ['courses'] as const

export function courseListKey(params: CourseListParams) {
  return [...coursesQueryKey, 'list', params] as const
}

export function useCoursesList(params: CourseListParams) {
  return useQuery({
    queryKey: courseListKey(params),
    queryFn: () => coursesApi.list(params),
    placeholderData: (previous) => previous,
  })
}

export function useCreateCourse() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: CoursePayload) => coursesApi.create(payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: coursesQueryKey })
    },
  })
}

export function useUpdateCourse() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: number
      payload: CourseUpdatePayload
    }) => coursesApi.update(id, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: coursesQueryKey })
    },
  })
}

export function useDeleteCourse() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (course: Course) => coursesApi.remove(course.id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: coursesQueryKey })
    },
  })
}

export function useDeleteAllCourses() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (adminToken: string) => coursesApi.removeAll(adminToken),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: coursesQueryKey })
      await queryClient.invalidateQueries({ queryKey: ['preferences'] })
      await queryClient.invalidateQueries({ queryKey: ['workload'] })
      await queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
}
