import { useQuery } from '@tanstack/react-query'
import { termsApi } from '@/services'

export const termsQueryKey = ['terms'] as const

export function useTermsList() {
  return useQuery({
    queryKey: termsQueryKey,
    queryFn: () => termsApi.list(),
  })
}
