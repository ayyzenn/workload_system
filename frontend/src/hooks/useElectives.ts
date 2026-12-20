import { useQuery } from '@tanstack/react-query'
import {
  electivesApi,
  type ElectiveHistoryListParams,
} from '@/services'

export const electivesQueryKey = ['electives'] as const

export function electiveHistoryListKey(params: ElectiveHistoryListParams) {
  return [...electivesQueryKey, 'history', params] as const
}

export function useElectiveHistoryList(params: ElectiveHistoryListParams) {
  return useQuery({
    queryKey: electiveHistoryListKey(params),
    queryFn: () => electivesApi.listHistory(params),
    placeholderData: (previous) => previous,
  })
}
