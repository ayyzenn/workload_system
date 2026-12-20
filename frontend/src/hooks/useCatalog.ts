import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  batchesApi,
  courseTypeTagsApi,
  programsApi,
  sectionsApi,
  termsApi,
  type BatchListParams,
  type BatchPayload,
  type CourseTypeTagPayload,
  type ProgramListParams,
  type ProgramPayload,
  type SectionListParams,
  type SectionPayload,
  type TermPayload,
} from '@/services'

export const programsQueryKey = (params: ProgramListParams = {}) =>
  ['programs', params] as const
export const batchesQueryKey = (params: BatchListParams = {}) =>
  ['batches', params] as const
export const sectionsCatalogKey = (params: SectionListParams = {}) =>
  ['sections', 'catalog', params] as const
export const courseTypeTagsKey = ['course-type-tags'] as const

export function useProgramsList(params: ProgramListParams = {}) {
  return useQuery({
    queryKey: programsQueryKey(params),
    queryFn: () => programsApi.list(params),
  })
}

export function useCreateProgram() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: ProgramPayload) => programsApi.create(payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['programs'] })
    },
  })
}

export function useUpdateProgram() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: ProgramPayload }) =>
      programsApi.update(id, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['programs'] })
    },
  })
}

export function useDeleteProgram() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => programsApi.remove(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['programs'] })
      await queryClient.invalidateQueries({ queryKey: ['batches'] })
      await queryClient.invalidateQueries({ queryKey: ['sections'] })
    },
  })
}

export function useBatchesList(params: BatchListParams = {}) {
  return useQuery({
    queryKey: batchesQueryKey(params),
    queryFn: () => batchesApi.list(params),
  })
}

export function useCreateBatch() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: BatchPayload) => batchesApi.create(payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['batches'] })
    },
  })
}

export function useUpdateBatch() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: BatchPayload }) =>
      batchesApi.update(id, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['batches'] })
    },
  })
}

export function useDeleteBatch() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => batchesApi.remove(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['batches'] })
    },
  })
}

export function useCatalogSections(params: SectionListParams = {}) {
  return useQuery({
    queryKey: sectionsCatalogKey(params),
    queryFn: () => sectionsApi.list(params),
  })
}

export function useCreateSection() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: SectionPayload) => sectionsApi.create(payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['sections'] })
    },
  })
}

export function useUpdateSection() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: SectionPayload }) =>
      sectionsApi.update(id, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['sections'] })
    },
  })
}

export function useDeleteSection() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => sectionsApi.remove(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['sections'] })
    },
  })
}

export function useCourseTypeTagsList() {
  return useQuery({
    queryKey: courseTypeTagsKey,
    queryFn: () => courseTypeTagsApi.list(),
  })
}

async function invalidateNoteTagQueries(
  queryClient: ReturnType<typeof useQueryClient>,
) {
  await queryClient.invalidateQueries({ queryKey: ['course-type-tags'] })
  await queryClient.invalidateQueries({ queryKey: ['preferences'] })
}

export function useCreateCourseTypeTag() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: CourseTypeTagPayload) =>
      courseTypeTagsApi.create(payload),
    onSuccess: async () => {
      await invalidateNoteTagQueries(queryClient)
    },
  })
}

export function useUpdateCourseTypeTag() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: number
      payload: CourseTypeTagPayload
    }) => courseTypeTagsApi.update(id, payload),
    onSuccess: async () => {
      await invalidateNoteTagQueries(queryClient)
    },
  })
}

export function useDeleteCourseTypeTag() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => courseTypeTagsApi.remove(id),
    onSuccess: async () => {
      await invalidateNoteTagQueries(queryClient)
    },
  })
}

export function useCreateTerm() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: TermPayload) => termsApi.create(payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['terms'] })
    },
  })
}

export function useUpdateTerm() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ id, payload }: { id: number; payload: TermPayload }) =>
      termsApi.update(id, payload),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['terms'] })
    },
  })
}

export function useDeleteTerm() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => termsApi.remove(id),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['terms'] })
    },
  })
}
