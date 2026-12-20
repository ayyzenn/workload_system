import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { unwrap } from '@/services/http'

export type Rank = {
  id: number
  code: string
  name: string
  sort_order: number
}

export type RankListResponse = {
  items: Rank[]
}

export const ranksApi = {
  list(): Promise<RankListResponse> {
    return unwrap(apiClient.get<RankListResponse>(`${API_PREFIX}/ranks`))
  },
}
