import { apiClient } from '@/services/client'
import { API_PREFIX } from '@/services/constants'
import { unwrap } from '@/services/http'
import {
  BACKUP_EXPORT_TIMEOUT_MS,
  BACKUP_IMPORT_TIMEOUT_MS,
  timeoutConfig,
} from '@/services/timeouts'
import { adminAuthHeaders } from '@/utils/adminAuth'

export const RESET_CONFIRM_PHRASE = 'RESET_ALL_DATA'

export type SystemResetResult = {
  success: boolean
  message: string
  truncated_tables: string[]
  preserved_tables: string[]
}

export type SystemBackupExportResult = {
  success: boolean
  message: string
  path: string
  filename: string
  counts: Record<string, number>
  exported_at: string
}

export type SystemBackupImportResult = {
  success: boolean
  message: string
  counts: Record<string, number>
}

export const systemApi = {
  exportAll(): Promise<SystemBackupExportResult> {
    return unwrap(
      apiClient.post<SystemBackupExportResult>(
        `${API_PREFIX}/system/export`,
        null,
        timeoutConfig(BACKUP_EXPORT_TIMEOUT_MS),
      ),
    )
  },
  /** Fetch a Settings backup previously saved on the server by exportAll. */
  async downloadSettingsBackup(filename: string): Promise<Blob> {
    const res = await apiClient.get(
      `${API_PREFIX}/system/backups/settings/${encodeURIComponent(filename)}`,
      {
        responseType: 'blob',
        ...timeoutConfig(BACKUP_EXPORT_TIMEOUT_MS),
      },
    )
    return res.data as Blob
  },
  importAll(
    payload: Record<string, unknown>,
  ): Promise<SystemBackupImportResult> {
    return unwrap(
      apiClient.post<SystemBackupImportResult>(
        `${API_PREFIX}/system/import`,
        { payload },
        timeoutConfig(BACKUP_IMPORT_TIMEOUT_MS),
      ),
    )
  },
  resetAllData(adminToken: string): Promise<SystemResetResult> {
    return unwrap(
      apiClient.post<SystemResetResult>(
        `${API_PREFIX}/system/reset`,
        { confirm: RESET_CONFIRM_PHRASE },
        { headers: adminAuthHeaders(adminToken) },
      ),
    )
  },
}
