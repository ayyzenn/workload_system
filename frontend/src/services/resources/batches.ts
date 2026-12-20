import { API_PREFIX } from '@/services/constants'
import { createCrudApi } from '@/services/http'
import type { SearchParams } from '@/services/types'

export type Batch = {
  id: number
  entry_year: number
  program_id: number
  label: string
  program_code: string | null
  program_name: string | null
  created_at: string
  updated_at: string
}

export type BatchPayload = {
  entry_year: number
  program_id: number
  label: string
}

export type BatchListParams = SearchParams & {
  program_id?: number
  entry_year?: number
}

export const batchesApi = createCrudApi<
  Batch,
  BatchPayload,
  BatchPayload,
  BatchListParams
>(`${API_PREFIX}/batches`)
