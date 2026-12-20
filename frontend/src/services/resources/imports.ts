import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { unwrap } from '@/services/http'
import { EXCEL_IMPORT_TIMEOUT_MS, timeoutConfig } from '@/services/timeouts'

export type ImportSeason = 'spring' | 'fall' | 'summer'
export type ImportMode = 'best_effort' | 'strict'

export type ExcelImportRequest = {
  file: File
  term_name: string
  season: ImportSeason
  year: number
  dry_run: boolean
  mode: ImportMode
}

export type StepStats = {
  step: string
  inserted: number
  skipped_existing: number
  skipped_invalid: number
}

export type ImportIssue = {
  severity: string
  sheet: string
  row: number | null
  column: string | null
  code: string
  message: string
  raw_value: unknown
}

export type ExcelImportReport = {
  success: boolean
  dry_run: boolean
  mode: string
  source_file: string
  started_at: string
  finished_at: string
  term_name: string
  stats: StepStats[]
  issues: ImportIssue[]
  summary: Record<string, number>
}

export const importsApi = {
  importExcel(request: ExcelImportRequest): Promise<ExcelImportReport> {
    const formData = new FormData()
    formData.append('file', request.file)
    formData.append('term_name', request.term_name)
    formData.append('season', request.season)
    formData.append('year', String(request.year))
    formData.append('dry_run', String(request.dry_run))
    formData.append('mode', request.mode)

    return unwrap(
      apiClient.post<ExcelImportReport>(`${API_PREFIX}/imports/excel`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        ...timeoutConfig(EXCEL_IMPORT_TIMEOUT_MS),
      }),
    )
  },

  importCourses(file: File, dryRun = false): Promise<ExcelImportReport> {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('dry_run', String(dryRun))

    return unwrap(
      apiClient.post<ExcelImportReport>(`${API_PREFIX}/imports/courses`, formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        ...timeoutConfig(EXCEL_IMPORT_TIMEOUT_MS),
      }),
    )
  },
}
