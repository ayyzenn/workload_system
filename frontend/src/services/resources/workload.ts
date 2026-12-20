import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { createCrudApi, unwrap } from '@/services/http'
import {
  DOCUMENT_EXPORT_TIMEOUT_MS,
  WORKLOAD_GENERATE_TIMEOUT_MS,
  timeoutConfig,
} from '@/services/timeouts'
import type { PaginationParams } from '@/services/types'

export type WorkloadAssignment = {
  id: number
  offering_id: number
  assignee_id: number
  preference_rank: number
  term_id: number | null
  term_name: string | null
  course_id: number | null
  course_code: string | null
  course_name: string | null
  credit_hours: number | null
  section_code: string | null
  faculty_id: number | null
  faculty_name: string | null
  assignee_kind: string | null
  created_at: string
  updated_at: string
}

export type WorkloadAssignmentPayload = {
  offering_id: number
  assignee_id: number
  preference_rank?: number
}

export type WorkloadAssignmentUpdatePayload = {
  offering_id: number
  assignee_id: number
  preference_rank: number
}

export type WorkloadListParams = PaginationParams & {
  term_id?: number
  offering_id?: number
  assignee_id?: number
  faculty_id?: number
  preference_rank?: number
}

export type WorkloadSummaryItem = {
  faculty_id: number
  faculty_name: string
  department_code: string | null
  rank_code: string | null
  offering_count: number
  total_credit_hours: number
}

export type WorkloadSummary = {
  term_id: number
  items: WorkloadSummaryItem[]
}

export type WorkloadSlot = {
  course_no: number | null
  course_code: string | null
  course_title: string | null
  section_code: string | null
  course_type: string | null
  credit_hours: number | null
  students: number | null
  offering_id: number | null
  is_visiting?: boolean
  load_level?: 'ok' | 'visiting' | 'error' | string | null
  load_message?: string | null
}

export type WorkloadPerson = {
  serial_no: number
  assignee_id: number | null
  faculty_id: number | null
  name: string
  designation: string | null
  department_code: string | null
  pref1_count: number
  pref2_count: number
  total_credit_hours: number
  max_courses?: number | null
  slots: WorkloadSlot[]
}

export type WorkloadUnassignedOffering = {
  offering_id: number
  course_code: string | null
  course_title: string | null
  section_code: string | null
  course_type: string | null
  credit_hours: number | null
  students: number | null
  offering_group: string | null
  batch_label: string | null
}

export type GeneratedWorkload = {
  term_id: number
  term_name: string
  max_slots: number
  unassigned_offering_count: number
  unassigned_offerings?: WorkloadUnassignedOffering[]
  people: WorkloadPerson[]
}

export type WorkloadFinalizeResult = {
  term_id: number
  status: 'draft' | 'active' | 'archived'
  activated: boolean
}

const base = createCrudApi<
  WorkloadAssignment,
  WorkloadAssignmentPayload,
  WorkloadAssignmentUpdatePayload,
  WorkloadListParams
>(`${API_PREFIX}/workload`)

export const workloadApi = {
  ...base,

  summary(termId: number): Promise<WorkloadSummary> {
    return unwrap(
      apiClient.get<WorkloadSummary>(`${API_PREFIX}/workload/summary`, {
        params: { term_id: termId },
      }),
    )
  },

  generate(termId: number, maxSlots = 5): Promise<GeneratedWorkload> {
    return unwrap(
      apiClient.get<GeneratedWorkload>(`${API_PREFIX}/workload/generate`, {
        params: { term_id: termId, max_slots: maxSlots },
        ...timeoutConfig(WORKLOAD_GENERATE_TIMEOUT_MS),
      }),
    )
  },

  unassignedCount(termId: number): Promise<{
    term_id: number
    unassigned_offering_count: number
  }> {
    return unwrap(
      apiClient.get<{ term_id: number; unassigned_offering_count: number }>(
        `${API_PREFIX}/workload/unassigned-count`,
        { params: { term_id: termId } },
      ),
    )
  },

  async exportExcel(
    termId: number,
    options?: { maxSlots?: number; departmentCode?: string | null },
  ): Promise<Blob> {
    const res = await apiClient.get(`${API_PREFIX}/workload/export/excel`, {
      params: {
        term_id: termId,
        max_slots: options?.maxSlots ?? 5,
        ...(options?.departmentCode && options.departmentCode !== 'all'
          ? { department_code: options.departmentCode }
          : {}),
      },
      responseType: 'blob',
      ...timeoutConfig(DOCUMENT_EXPORT_TIMEOUT_MS),
    })
    return res.data as Blob
  },

  async exportUnassignedExcel(
    termId: number,
    options?: {
      maxSlots?: number
      kind?: 'all' | 'labs' | 'courses' | null
      offeringGroup?: string | null
    },
  ): Promise<Blob> {
    const res = await apiClient.get(
      `${API_PREFIX}/workload/export/unassigned/excel`,
      {
        params: {
          term_id: termId,
          max_slots: options?.maxSlots ?? 5,
          ...(options?.kind && options.kind !== 'all'
            ? { kind: options.kind }
            : {}),
          ...(options?.offeringGroup && options.offeringGroup !== 'all'
            ? { offering_group: options.offeringGroup }
            : {}),
        },
        responseType: 'blob',
        ...timeoutConfig(DOCUMENT_EXPORT_TIMEOUT_MS),
      },
    )
    return res.data as Blob
  },

  async exportPdf(termId: number, maxSlots = 5): Promise<Blob> {
    const res = await apiClient.get(`${API_PREFIX}/workload/export/pdf`, {
      params: { term_id: termId, max_slots: maxSlots },
      responseType: 'blob',
      ...timeoutConfig(DOCUMENT_EXPORT_TIMEOUT_MS),
    })
    return res.data as Blob
  },

  finalize(termId: number): Promise<WorkloadFinalizeResult> {
    return unwrap(
      apiClient.post<WorkloadFinalizeResult>(
        `${API_PREFIX}/workload/finalize`,
        null,
        { params: { term_id: termId } },
      ),
    )
  },
}
