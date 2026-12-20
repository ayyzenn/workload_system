import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { unwrap } from '@/services/http'

export type Section = {
  id: number
  code: string
  program_id: number
  study_year: number
  section_letter: string
  program_code: string | null
  program_name: string | null
}

export type SectionPayload = {
  code: string
  program_id: number
  study_year: number
  section_letter: string
}

export type SectionListParams = {
  program_id?: number
}

export type SectionListResponse = {
  items: Section[]
}

export const sectionsApi = {
  list(params: SectionListParams = {}): Promise<SectionListResponse> {
    return unwrap(
      apiClient.get<SectionListResponse>(`${API_PREFIX}/sections`, { params }),
    )
  },
  create(payload: SectionPayload): Promise<Section> {
    return unwrap(apiClient.post<Section>(`${API_PREFIX}/sections`, payload))
  },
  update(id: number, payload: SectionPayload): Promise<Section> {
    return unwrap(apiClient.put<Section>(`${API_PREFIX}/sections/${id}`, payload))
  },
  async remove(id: number): Promise<void> {
    await apiClient.delete(`${API_PREFIX}/sections/${id}`)
  },
}
