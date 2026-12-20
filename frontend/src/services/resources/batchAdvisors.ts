import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { createCrudApi } from '@/services/http'
import { DOCUMENT_EXPORT_TIMEOUT_MS, timeoutConfig } from '@/services/timeouts'
import type { SearchParams } from '@/services/types'

export type BatchAdvisor = {
  id: number
  faculty_id: number
  faculty_name: string
  faculty_full_name: string
  designation: string | null
  department_id: number | null
  department_code: string | null
  department_name: string | null
  batch_id: number | null
  batch_label: string
  entry_year: number
  program_code: string
  notes: string | null
  created_at: string
  updated_at: string
}

export type BatchAdvisorPayload = {
  faculty_id: number
  batch_id?: number | null
  entry_year?: number | null
  program_code?: string | null
  notes?: string | null
}

export type BatchAdvisorListParams = SearchParams & {
  program_code?: string
  entry_year?: number
}

export type BatchAdvisorExportParams = {
  program_code?: string
  entry_year?: number
  q?: string
}

const batchAdvisorsCrud = createCrudApi<
  BatchAdvisor,
  BatchAdvisorPayload,
  BatchAdvisorPayload,
  BatchAdvisorListParams
>(`${API_PREFIX}/batch-advisors`)

export const batchAdvisorsApi = {
  ...batchAdvisorsCrud,
  async downloadExcel(params: BatchAdvisorExportParams = {}): Promise<Blob> {
    const res = await apiClient.get(`${API_PREFIX}/batch-advisors/export/excel`, {
      params: {
        ...(params.program_code ? { program_code: params.program_code } : {}),
        ...(params.entry_year != null ? { entry_year: params.entry_year } : {}),
        ...(params.q ? { q: params.q } : {}),
      },
      responseType: 'blob',
      ...timeoutConfig(DOCUMENT_EXPORT_TIMEOUT_MS),
    })
    return res.data as Blob
  },
}
