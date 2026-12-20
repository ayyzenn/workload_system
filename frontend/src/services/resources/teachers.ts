import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { createCrudApi } from '@/services/http'
import { DOCUMENT_EXPORT_TIMEOUT_MS, timeoutConfig } from '@/services/timeouts'
import type { SearchParams } from '@/services/types'

export type Teacher = {
  id: number
  department_id: number
  rank_id: number
  full_name: string
  display_name: string
  sort_order: number
  max_courses: number
  is_active: boolean
  on_leave: boolean
  department_code: string | null
  department_name: string | null
  rank_code: string | null
  rank_name: string | null
  assignee_id: number | null
  created_at: string
  updated_at: string
}

export type TeacherCreatePayload = {
  department_id: number
  rank_id: number
  full_name: string
  display_name: string
  max_courses?: number
  is_active?: boolean
  on_leave?: boolean
}

export type TeacherUpdatePayload = {
  department_id: number
  rank_id: number
  full_name: string
  display_name: string
  max_courses: number
  is_active: boolean
  on_leave: boolean
}

export type TeacherListParams = SearchParams & {
  department_id?: number
  is_active?: boolean
}

export type TeacherExportParams = {
  department_id?: number
  is_active?: boolean
  q?: string
}

const teachersCrud = createCrudApi<
  Teacher,
  TeacherCreatePayload,
  TeacherUpdatePayload,
  TeacherListParams
>(`${API_PREFIX}/teachers`)

export const teachersApi = {
  ...teachersCrud,
  async downloadExcel(params: TeacherExportParams = {}): Promise<Blob> {
    const res = await apiClient.get(`${API_PREFIX}/teachers/export/excel`, {
      params: {
        ...(params.department_id != null
          ? { department_id: params.department_id }
          : {}),
        ...(params.is_active != null ? { is_active: params.is_active } : {}),
        ...(params.q ? { q: params.q } : {}),
      },
      responseType: 'blob',
      ...timeoutConfig(DOCUMENT_EXPORT_TIMEOUT_MS),
    })
    return res.data as Blob
  },
}
