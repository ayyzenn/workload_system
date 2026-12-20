import type { ToastInput } from '@/context/ToastProvider'
import { getErrorMessage } from '@/services'
import { downloadBlob } from '@/utils/downloadBlob'

/** Result shape returned by the server-side backup export endpoints. */
export type SavedServerBackup = {
  filename: string
  path: string
}

/**
 * After a backup was saved on the server, fetch that same file and hand it to
 * the browser as a download. Returns the toast to show: success when both
 * steps worked, or a warning that the server copy exists but the download
 * failed.
 */
export async function downloadSavedBackup(
  saved: SavedServerBackup,
  fetchBlob: (filename: string) => Promise<Blob>,
  successTitle: string,
): Promise<ToastInput> {
  try {
    const blob = await fetchBlob(saved.filename)
    downloadBlob(blob, saved.filename)
    return {
      tone: 'success',
      title: successTitle,
      description: `Saved on the server at ${saved.path} and downloaded as ${saved.filename}.`,
      durationMs: 5000,
    }
  } catch (error) {
    return {
      tone: 'danger',
      title: 'Download failed',
      description: `The backup was saved on the server at ${saved.path}, but the browser download failed: ${getErrorMessage(error)}`,
      durationMs: 8000,
    }
  }
}
