export { apiClient, getApiBaseUrl } from '@/services/client'
export {
  ApiError,
  getErrorMessage,
  isApiError,
  toApiError,
} from '@/services/errors'
export { API_PREFIX } from '@/services/constants'
export {
  BACKUP_EXPORT_TIMEOUT_MS,
  BACKUP_IMPORT_TIMEOUT_MS,
  BULK_DELETE_TIMEOUT_MS,
  DEFAULT_API_TIMEOUT_MS,
  DOCUMENT_EXPORT_TIMEOUT_MS,
  EXCEL_IMPORT_TIMEOUT_MS,
  PREFERENCE_IMPORT_TIMEOUT_MS,
  WORKLOAD_GENERATE_TIMEOUT_MS,
  timeoutConfig,
} from '@/services/timeouts'
export { createCrudApi, unwrap } from '@/services/http'
export type {
  ApiErrorBody,
  HealthResponse,
  Paginated,
  PaginationParams,
  SearchParams,
} from '@/services/types'

export { healthApi } from '@/services/resources/health'
export {
  departmentsApi,
  type Department,
  type DepartmentListParams,
  type DepartmentPayload,
} from '@/services/resources/departments'
export {
  teachersApi,
  type Teacher,
  type TeacherCreatePayload,
  type TeacherListParams,
  type TeacherUpdatePayload,
} from '@/services/resources/teachers'
export {
  batchAdvisorsApi,
  type BatchAdvisor,
  type BatchAdvisorListParams,
  type BatchAdvisorPayload,
} from '@/services/resources/batchAdvisors'
export {
  ranksApi,
  type Rank,
  type RankListResponse,
} from '@/services/resources/ranks'
export {
  termsApi,
  type Term,
  type TermListResponse,
  type TermPayload,
  type TermSeason,
  type TermStatus,
} from '@/services/resources/terms'
export {
  sectionsApi,
  type Section,
  type SectionListParams,
  type SectionPayload,
} from '@/services/resources/sections'
export {
  courseTypeTagsApi,
  type CourseTypeTag,
  type CourseTypeTagListResponse,
  type CourseTypeTagPayload,
} from '@/services/resources/courseTypeTags'
export {
  programsApi,
  type Program,
  type ProgramListParams,
  type ProgramPayload,
} from '@/services/resources/programs'
export {
  batchesApi,
  type Batch,
  type BatchListParams,
  type BatchPayload,
} from '@/services/resources/batches'
export {
  coursesApi,
  type Course,
  type CourseBulkDeleteResult,
  type CourseListParams,
  type CoursePayload,
  type CourseUpdatePayload,
} from '@/services/resources/courses'
export {
  preferencesApi,
  type OfferingGroup,
  type Preference,
  type PreferenceAssigneeOption,
  type PreferenceBoardGroup,
  type PreferenceBoardLoadStatusItem,
  type PreferenceBoardResponse,
  type PreferenceBoardRow,
  type PreferenceBoardRowPatchResponse,
  type PreferenceBoardRowUpdate,
  type PreferenceBoardReorderPayload,
  type PreferenceDraft,
  type PreferenceDraftCreatePayload,
  type PreferenceDraftListResponse,
  type PreferenceImportIssue,
  type PreferenceImportReport,
  type PreferenceCopyPayload,
  type PreferenceUnassignPayload,
  type PreferenceUnassignResult,
  type PreferenceListParams,
  type PreferenceLoadStatus,
  type PreferenceLoadStatusLevel,
  type PreferencePayload,
} from '@/services/resources/preferences'
export {
  workloadApi,
  type GeneratedWorkload,
  type WorkloadAssignment,
  type WorkloadAssignmentPayload,
  type WorkloadAssignmentUpdatePayload,
  type WorkloadFinalizeResult,
  type WorkloadListParams,
  type WorkloadPerson,
  type WorkloadSlot,
  type WorkloadSummary,
  type WorkloadSummaryItem,
  type WorkloadUnassignedOffering,
} from '@/services/resources/workload'
export {
  importsApi,
  type ExcelImportReport,
  type ExcelImportRequest,
  type ImportIssue,
  type ImportMode,
  type ImportSeason,
  type StepStats,
} from '@/services/resources/imports'
export {
  systemApi,
  RESET_CONFIRM_PHRASE,
  type SystemBackupExportResult,
  type SystemBackupImportResult,
  type SystemResetResult,
} from '@/services/resources/system'
export {
  auditApi,
  type AuditLog,
  type AuditListParams,
} from '@/services/resources/audit'
export {
  electivesApi,
  type ElectiveHistoryListParams,
  type ElectiveOfferingHistory,
} from '@/services/resources/electives'
