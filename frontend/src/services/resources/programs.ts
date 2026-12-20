import { API_PREFIX } from '@/services/constants'
import { createCrudApi } from '@/services/http'
import type { SearchParams } from '@/services/types'

export type Program = {
  id: number
  code: string
  name: string
  department_id: number | null
  department_code: string | null
  department_name: string | null
  created_at: string
  updated_at: string
}

export type ProgramPayload = {
  code: string
  name: string
  department_id?: number | null
}

export type ProgramListParams = SearchParams

export const programsApi = createCrudApi<
  Program,
  ProgramPayload,
  ProgramPayload,
  ProgramListParams
>(`${API_PREFIX}/programs`)
