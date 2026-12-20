import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { unwrap } from '@/services/http'

export type CourseTypeTag = {
  id: number
  code: string
  label: string
  category: string
  program_id: number | null
}

export type CourseTypeTagPayload = {
  label: string
}

export type CourseTypeTagListResponse = {
  items: CourseTypeTag[]
}

export const courseTypeTagsApi = {
  list(): Promise<CourseTypeTagListResponse> {
    return unwrap(
      apiClient.get<CourseTypeTagListResponse>(`${API_PREFIX}/course-type-tags`),
    )
  },
  create(payload: CourseTypeTagPayload): Promise<CourseTypeTag> {
    return unwrap(
      apiClient.post<CourseTypeTag>(`${API_PREFIX}/course-type-tags`, payload),
    )
  },
  update(id: number, payload: CourseTypeTagPayload): Promise<CourseTypeTag> {
    return unwrap(
      apiClient.put<CourseTypeTag>(
        `${API_PREFIX}/course-type-tags/${id}`,
        payload,
      ),
    )
  },
  async remove(id: number): Promise<void> {
    await apiClient.delete(`${API_PREFIX}/course-type-tags/${id}`)
  },
}
