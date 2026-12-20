import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { createCrudApi, unwrap } from '@/services/http'
import type { SearchParams } from '@/services/types'
import {
  BULK_DELETE_TIMEOUT_MS,
  DOCUMENT_EXPORT_TIMEOUT_MS,
  timeoutConfig,
} from '@/services/timeouts'
import { adminAuthHeaders } from '@/utils/adminAuth'

export type Course = {
  id: number
  code: string
  name: string
  credit_hours: string | number
  department_id: number | null
  semester: string | null
  department_code?: string | null
  department_name?: string | null
  prerequisite_codes?: string[]
  is_active: boolean
  created_at: string
  updated_at: string
}

export type CoursePayload = {
  code: string
  name: string
  credit_hours: number | string
  department_id?: number | null
  semester?: string | null
  is_active?: boolean
}

export type CourseUpdatePayload = {
  code: string
  name: string
  credit_hours: number | string
  department_id?: number | null
  semester?: string | null
  is_active: boolean
}

export type CourseListParams = SearchParams & {
  is_active?: boolean
  department_id?: number
  kind?: 'all' | 'labs' | 'courses'
}

export type CourseBulkDeleteResult = {
  deleted_courses: number
  deleted_offerings: number
  deleted_prerequisites: number
  deleted_planned_core_strengths: number
}

const coursesCrud = createCrudApi<
  Course,
  CoursePayload,
  CourseUpdatePayload,
  CourseListParams
>(`${API_PREFIX}/courses`)

export const coursesApi = {
  ...coursesCrud,
  removeAll(adminToken: string): Promise<CourseBulkDeleteResult> {
    return unwrap(
      apiClient.delete<CourseBulkDeleteResult>(`${API_PREFIX}/courses`, {
        headers: adminAuthHeaders(adminToken),
        ...timeoutConfig(BULK_DELETE_TIMEOUT_MS),
      }),
    )
  },
  async downloadExcel(params: CourseListParams = {}): Promise<Blob> {
    const res = await apiClient.get(`${API_PREFIX}/courses/export/excel`, {
      params: {
        ...(params.q ? { q: params.q } : {}),
        ...(params.is_active != null ? { is_active: params.is_active } : {}),
        ...(params.department_id != null
          ? { department_id: params.department_id }
          : {}),
        ...(params.kind && params.kind !== 'all' ? { kind: params.kind } : {}),
      },
      responseType: 'blob',
      ...timeoutConfig(DOCUMENT_EXPORT_TIMEOUT_MS),
    })
    return res.data as Blob
  },
}
