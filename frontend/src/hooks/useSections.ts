import { useQuery } from '@tanstack/react-query'
import { sectionsApi, type SectionListParams } from '@/services'

export const sectionsQueryKey = ['sections'] as const

export function sectionListKey(params: SectionListParams) {
  return [...sectionsQueryKey, 'list', params] as const
}

export function useSectionsList(params: SectionListParams = {}) {
  return useQuery({
    queryKey: sectionListKey(params),
    queryFn: () => sectionsApi.list(params),
    staleTime: 60_000,
  })
}
