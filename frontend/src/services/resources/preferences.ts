import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { createCrudApi, unwrap } from '@/services/http'
import {
  BACKUP_EXPORT_TIMEOUT_MS,
  DOCUMENT_EXPORT_TIMEOUT_MS,
  PREFERENCE_IMPORT_TIMEOUT_MS,
  timeoutConfig,
} from '@/services/timeouts'
import type { PaginationParams } from '@/services/types'

export type OfferingGroup = 'regular' | 'repeat' | 'graduate' | 'ms_cs' | 'ms_ds'

export type Preference = {
  id: number
  term_id: number
  course_id: number
  section_id: number
  batch_id: number | null
  curriculum_slot_id: number | null
  expected_students: number | null
  offering_group: OfferingGroup
  notes: string | null
  assignee_id: number | null
  preference_rank: number | null
  term_name: string | null
  course_code: string | null
  course_name: string | null
  section_code: string | null
  batch_label: string | null
  curriculum_slot_label: string | null
  assignee_label: string | null
  created_at: string
  updated_at: string
}

export type PreferencePayload = {
  term_id: number
  course_id: number
  section_id: number
  batch_id?: number | null
  curriculum_slot_id?: number | null
  expected_students?: number | null
  offering_group?: OfferingGroup
  notes?: string | null
  assignee_id?: number | null
}

export type PreferenceListParams = PaginationParams & {
  term_id?: number
  course_id?: number
  section_id?: number
  batch_id?: number
  assignee_id?: number
}

export type PreferenceAssigneeOption = {
  id: number
  label: string
  kind: string
  rank_code: string | null
  department_code: string | null
  faculty_id?: number | null
}

export type PreferenceLoadStatusLevel = 'ok' | 'visiting' | 'error'

export type PreferenceLoadStatus = {
  level: PreferenceLoadStatusLevel
  message: string | null
  count: number
  rank_code: string | null
  assignee_id: number | null
  max_courses: number | null
}

export type PreferenceBoardRow = {
  id: number
  course_id: number
  section_id: number
  course_code: string
  course_name: string
  section_code: string
  note: string | null
  credit_hours: number | null
  expected_students: number | null
  offering_group: OfferingGroup
  batch_id: number | null
  batch_label: string | null
  batch_entry_year: number | null
  batch_program_code: string | null
  pref_v1_assignee_id: number | null
  pref_v1_label: string | null
  pref1_assignee_id: number | null
  pref1_label: string | null
  pref2_assignee_id: number | null
  pref2_label: string | null
  load_status: PreferenceLoadStatus | null
}

export type PreferenceBoardLoadStatusItem = {
  offering_id: number
  load_status: PreferenceLoadStatus | null
}

export type PreferenceBoardRowPatchResponse = {
  row: PreferenceBoardRow
  load_statuses: PreferenceBoardLoadStatusItem[]
}

export type PreferenceBoardGroup = {
  batch_id: number | null
  batch_label: string
  program_code: string | null
  entry_year: number | null
  offering_group: OfferingGroup
  rows: PreferenceBoardRow[]
}

export type PreferenceBoardResponse = {
  term_id: number
  term_name: string
  assignee_options: PreferenceAssigneeOption[]
  note_options: string[]
  groups: PreferenceBoardGroup[]
}

export type PreferenceBoardRowUpdate = {
  course_id?: number
  expected_students?: number | null
  clear_expected_students?: boolean
  section_id?: number
  batch_id?: number | null
  clear_batch?: boolean
  note?: string | null
  clear_note?: boolean
  pref_v1_assignee_id?: number
  clear_pref_v1?: boolean
  pref1_assignee_id?: number
  pref2_assignee_id?: number
  clear_pref1?: boolean
  clear_pref2?: boolean
}

export type PreferenceBoardReorderPayload = {
  term_id: number
  batch_id: number | null
  offering_group?: OfferingGroup | null
  ordered_ids: number[]
}

export type PreferenceDraft = {
  id: number
  term_id: number
  name: string
  row_count: number
  created_at: string
  updated_at: string
}

export type PreferenceDraftListResponse = {
  items: PreferenceDraft[]
  total: number
}

export type PreferenceDraftCreatePayload = {
  term_id: number
  name?: string | null
}

export type PreferenceImportIssue = {
  row: number | null
  course_code: string | null
  section_code: string | null
  rank: number | null
  reason: string | null
  message: string | null
}

export type PreferenceImportReport = {
  term_id: number
  term_name: string
  mode: string
  source_term_name: string | null
  removed: number
  created: number
  skipped: PreferenceImportIssue[]
  warnings: PreferenceImportIssue[]
}

export type PreferenceCopyPayload = {
  source_term_id: number
  target_term_id: number
}

export type PreferenceUnassignPayload = {
  term_id: number
  offering_ids?: number[] | null
  clear_pref1?: boolean
  clear_pref2?: boolean
}

export type PreferenceUnassignResult = {
  term_id: number
  offerings_touched: number
  cleared_pref1: number
  cleared_pref2: number
}

export type PreferenceBackupExportResult = {
  success: boolean
  message: string
  path: string
  filename: string
  term_id?: number | null
  draft_id?: number | null
  exported_at?: string | null
}

const crud = createCrudApi<
  Preference,
  PreferencePayload,
  PreferencePayload,
  PreferenceListParams
>(`${API_PREFIX}/preferences`)

export const preferencesApi = {
  ...crud,
  board(termId: number) {
    return unwrap(
      apiClient.get<PreferenceBoardResponse>(`${API_PREFIX}/preferences/board`, {
        params: { term_id: termId },
      }),
    )
  },
  updateBoardRow(id: number, payload: PreferenceBoardRowUpdate) {
    return unwrap(
      apiClient.patch<PreferenceBoardRowPatchResponse>(
        `${API_PREFIX}/preferences/${id}/board-row`,
        payload,
      ),
    )
  },
  reorderBoard(payload: PreferenceBoardReorderPayload) {
    return unwrap(
      apiClient.put<PreferenceBoardResponse>(
        `${API_PREFIX}/preferences/board/reorder`,
        payload,
      ),
    )
  },
  listDrafts(termId: number) {
    return unwrap(
      apiClient.get<PreferenceDraftListResponse>(`${API_PREFIX}/preferences/drafts`, {
        params: { term_id: termId },
      }),
    )
  },
  createDraft(payload: PreferenceDraftCreatePayload) {
    return unwrap(
      apiClient.post<PreferenceDraft>(`${API_PREFIX}/preferences/drafts`, payload),
    )
  },
  loadDraft(draftId: number) {
    return unwrap(
      apiClient.post<PreferenceBoardResponse>(
        `${API_PREFIX}/preferences/drafts/${draftId}/load`,
        null,
        timeoutConfig(PREFERENCE_IMPORT_TIMEOUT_MS),
      ),
    )
  },
  deleteDraft(draftId: number) {
    return apiClient.delete(`${API_PREFIX}/preferences/drafts/${draftId}`).then(() => undefined)
  },
  async exportBoard(termId: number): Promise<PreferenceBackupExportResult> {
    return unwrap(
      apiClient.post<PreferenceBackupExportResult>(`${API_PREFIX}/preferences/export`, null, {
        params: { term_id: termId },
        ...timeoutConfig(BACKUP_EXPORT_TIMEOUT_MS),
      }),
    )
  },
  async exportBoardExcel(
    termId: number,
    options?: {
      batchId?: number | null
      departmentCode?: string | null
      offeringKind?: 'both' | 'courses' | 'labs' | null
      programCode?: string | null
      programCodes?: string[] | null
      entryYear?: number | null
      entryYears?: number[] | null
      typeCategory?: string | null
      typeNote?: string | null
      offeringGroup?: OfferingGroup | null
    },
  ): Promise<PreferenceBackupExportResult> {
    const programCodes =
      options?.programCodes?.filter(Boolean) ??
      (options?.programCode ? [options.programCode] : [])
    const entryYears =
      options?.entryYears ??
      (options?.entryYear != null ? [options.entryYear] : [])
    return unwrap(
      apiClient.post<PreferenceBackupExportResult>(
        `${API_PREFIX}/preferences/export/excel`,
        null,
        {
          params: {
            term_id: termId,
            ...(options?.batchId != null ? { batch_id: options.batchId } : {}),
            ...(options?.departmentCode
              ? { department_code: options.departmentCode }
              : {}),
            ...(options?.offeringKind && options.offeringKind !== 'both'
              ? { offering_kind: options.offeringKind }
              : {}),
            ...(programCodes.length > 0
              ? { program_code: programCodes.join(',') }
              : {}),
            ...(entryYears.length > 0
              ? { entry_years: entryYears.join(',') }
              : {}),
            ...(options?.typeCategory ? { type_category: options.typeCategory } : {}),
            ...(options?.typeNote ? { type_note: options.typeNote } : {}),
            ...(options?.offeringGroup
              ? { offering_group: options.offeringGroup }
              : {}),
          },
          ...timeoutConfig(DOCUMENT_EXPORT_TIMEOUT_MS),
        },
      ),
    )
  },
  async downloadBoardExcel(
    termId: number,
    options?: {
      batchId?: number | null
      departmentCode?: string | null
      offeringKind?: 'both' | 'courses' | 'labs' | null
      programCode?: string | null
      programCodes?: string[] | null
      entryYear?: number | null
      entryYears?: number[] | null
      typeCategory?: string | null
      typeNote?: string | null
      offeringGroup?: OfferingGroup | null
    },
  ): Promise<Blob> {
    const programCodes =
      options?.programCodes?.filter(Boolean) ??
      (options?.programCode ? [options.programCode] : [])
    const entryYears =
      options?.entryYears ??
      (options?.entryYear != null ? [options.entryYear] : [])
    const res = await apiClient.get(`${API_PREFIX}/preferences/export/excel/file`, {
      params: {
        term_id: termId,
        ...(options?.batchId != null ? { batch_id: options.batchId } : {}),
        ...(options?.departmentCode
          ? { department_code: options.departmentCode }
          : {}),
        ...(options?.offeringKind && options.offeringKind !== 'both'
          ? { offering_kind: options.offeringKind }
          : {}),
        ...(programCodes.length > 0
          ? { program_code: programCodes.join(',') }
          : {}),
        ...(entryYears.length > 0
          ? { entry_years: entryYears.join(',') }
          : {}),
        ...(options?.typeCategory ? { type_category: options.typeCategory } : {}),
        ...(options?.typeNote ? { type_note: options.typeNote } : {}),
        ...(options?.offeringGroup
          ? { offering_group: options.offeringGroup }
          : {}),
      },
      responseType: 'blob',
      ...timeoutConfig(DOCUMENT_EXPORT_TIMEOUT_MS),
    })
    return res.data as Blob
  },
  unassign(payload: PreferenceUnassignPayload): Promise<PreferenceUnassignResult> {
    return unwrap(
      apiClient.post<PreferenceUnassignResult>(
        `${API_PREFIX}/preferences/board/unassign`,
        payload,
      ),
    )
  },
  async exportDraft(draftId: number): Promise<PreferenceBackupExportResult> {
    return unwrap(
      apiClient.post<PreferenceBackupExportResult>(
        `${API_PREFIX}/preferences/drafts/${draftId}/export`,
        null,
        timeoutConfig(BACKUP_EXPORT_TIMEOUT_MS),
      ),
    )
  },
  importBoard(termId: number, file: File): Promise<PreferenceImportReport> {
    const formData = new FormData()
    formData.append('file', file)
    return unwrap(
      apiClient.post<PreferenceImportReport>(
        `${API_PREFIX}/preferences/import`,
        formData,
        {
          params: { term_id: termId },
          headers: { 'Content-Type': 'multipart/form-data' },
          ...timeoutConfig(PREFERENCE_IMPORT_TIMEOUT_MS),
        },
      ),
    )
  },
  copyBoard(payload: PreferenceCopyPayload): Promise<PreferenceImportReport> {
    return unwrap(
      apiClient.post<PreferenceImportReport>(
        `${API_PREFIX}/preferences/copy`,
        payload,
        timeoutConfig(PREFERENCE_IMPORT_TIMEOUT_MS),
      ),
    )
  },
}
