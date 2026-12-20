/**
 * Per-request Axios timeouts.
 *
 * Ordinary CRUD keeps a short default so hung APIs fail quickly.
 * Long-running import/export/restore calls override timeout on that request
 * only — do not raise the global client timeout to hide those operations.
 *
 * A frontend timeout does not cancel the backend. Destructive imports must
 * not be auto-retried; the UI busy-gates in-flight clicks only.
 */

/** Default for list/get/create/update/delete and other ordinary API calls. */
export const DEFAULT_API_TIMEOUT_MS = 15_000

/**
 * Excel workbook import (full pipeline or course-catalog sheet).
 * Uploads are capped at 15 MiB; openpyxl parse plus many inserts can exceed 15s.
 */
export const EXCEL_IMPORT_TIMEOUT_MS = 90_000

/**
 * Preference board JSON import, copy-from-term, and load-draft.
 * Replaces the live board for a term; typically smaller than a full backup.
 */
export const PREFERENCE_IMPORT_TIMEOUT_MS = 60_000

/** Full system backup: serialize all tables (including audit) and write JSON. */
export const BACKUP_EXPORT_TIMEOUT_MS = 60_000

/**
 * Full system restore: truncate then insert every backup table.
 * Heavier than export; a departmental dump with audit history can run well
 * past 60s.
 */
export const BACKUP_IMPORT_TIMEOUT_MS = 120_000

/**
 * Server-side document generation: workload PDF, workload Excel, preference
 * Excel, and catalog/list Excel downloads. PDF and workload Excel also run
 * workload generate before rendering.
 */
export const DOCUMENT_EXPORT_TIMEOUT_MS = 90_000

/**
 * Cold GET /workload/generate. The server caches the result for 20s; the first
 * generation of a large term can exceed the 15s default.
 */
export const WORKLOAD_GENERATE_TIMEOUT_MS = 45_000

/** Bulk DELETE /courses (cascades offerings and related rows). */
export const BULK_DELETE_TIMEOUT_MS = 60_000

/** Axios config fragment; per-request `timeout` overrides the client default. */
export function timeoutConfig(timeoutMs: number): { timeout: number } {
  return { timeout: timeoutMs }
}
