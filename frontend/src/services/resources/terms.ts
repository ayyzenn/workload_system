import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { unwrap } from '@/services/http'

export type TermSeason = 'spring' | 'fall' | 'summer'
export type TermStatus = 'draft' | 'active' | 'archived'

export type Term = {
  id: number
  name: string
  season: TermSeason
  year: number
  status: TermStatus
  starts_on: string | null
  ends_on: string | null
}

export type TermPayload = {
  name: string
  season: TermSeason
  year: number
  status: TermStatus
  starts_on?: string | null
  ends_on?: string | null
}

export type TermListResponse = {
  items: Term[]
}

export const termsApi = {
  list(): Promise<TermListResponse> {
    return unwrap(apiClient.get<TermListResponse>(`${API_PREFIX}/terms`))
  },
  create(payload: TermPayload): Promise<Term> {
    return unwrap(apiClient.post<Term>(`${API_PREFIX}/terms`, payload))
  },
  update(id: number, payload: TermPayload): Promise<Term> {
    return unwrap(apiClient.put<Term>(`${API_PREFIX}/terms/${id}`, payload))
  },
  async remove(id: number): Promise<void> {
    await apiClient.delete(`${API_PREFIX}/terms/${id}`)
  },
}
