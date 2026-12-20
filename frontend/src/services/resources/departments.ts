import { API_PREFIX } from '@/services/constants'
import { createCrudApi } from '@/services/http'
import type { SearchParams } from '@/services/types'

export type Department = {
  id: number
  code: string
  name: string
  created_at: string
  updated_at: string
}

export type DepartmentPayload = {
  code: string
  name: string
}

export type DepartmentListParams = SearchParams

export const departmentsApi = createCrudApi<
  Department,
  DepartmentPayload,
  DepartmentPayload,
  DepartmentListParams
>(`${API_PREFIX}/departments`)
