import { useQuery } from '@tanstack/react-query'
import { ranksApi } from '@/services'

export const ranksQueryKey = ['ranks'] as const

export function useRanksList() {
  return useQuery({
    queryKey: ranksQueryKey,
    queryFn: () => ranksApi.list(),
  })
}
