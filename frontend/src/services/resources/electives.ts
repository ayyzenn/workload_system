import { API_PREFIX } from '@/services/constants'
import { apiClient } from '@/services/client'
import { unwrap } from '@/services/http'
import { DOCUMENT_EXPORT_TIMEOUT_MS, timeoutConfig } from '@/services/timeouts'
import type { Paginated, PaginationParams } from '@/services/types'
import type { TermSeason } from '@/services/resources/terms'

export type ElectiveOfferingHistory = {
  id: number
  year: number
  offering_year: number
  season: TermSeason
  program_code: string
  course_code: string
  course_title: string
  credits: number | null
  section: string
  notes: string | null
  department: string | null
  created_at: string
  updated_at: string
}

export type ElectiveHistoryListParams = PaginationParams & {
  year?: number
  season?: TermSeason
  program_code?: string
}

function cleanHistoryParams(
  params: ElectiveHistoryListParams,
): ElectiveHistoryListParams {
  const cleaned: ElectiveHistoryListParams = {}
  if (params.skip != null) {
    cleaned.skip = params.skip
  }
  if (params.limit != null) {
    // Backend MAX_PAGE_LIMIT is 200.
    cleaned.limit = Math.min(Math.max(1, params.limit), 200)
  }
  if (typeof params.year === 'number' && Number.isFinite(params.year)) {
    cleaned.year = params.year
  }
  if (params.season) {
    cleaned.season = params.season
  }
  if (params.program_code?.trim()) {
    cleaned.program_code = params.program_code.trim()
  }
  return cleaned
}

export const electivesApi = {
  listHistory(
    params: ElectiveHistoryListParams = {},
  ): Promise<Paginated<ElectiveOfferingHistory>> {
    return unwrap(
      apiClient.get<Paginated<ElectiveOfferingHistory>>(
        `${API_PREFIX}/electives/history`,
        { params: cleanHistoryParams(params) },
      ),
    )
  },
  async downloadExcel(
    params: Omit<ElectiveHistoryListParams, 'skip' | 'limit'> = {},
  ): Promise<Blob> {
    const res = await apiClient.get(`${API_PREFIX}/electives/export/excel`, {
      params: cleanHistoryParams(params),
      responseType: 'blob',
      ...timeoutConfig(DOCUMENT_EXPORT_TIMEOUT_MS),
    })
    return res.data as Blob
  },
}
