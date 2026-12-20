/** Not mounted on PreferencesPage. Backend draft APIs remain live.

Named in-DB snapshots were built as a UI that was never wired. Portable JSON
import/export on Preferences is the supported path. Do not delete
`GET/POST /preferences/drafts` while this dialog exists.
*/
import { Modal } from '@/components/Modal'
import type { PreferenceDraft } from '@/services'
import './LoadDraftDialog.css'

type LoadDraftDialogProps = {
  open: boolean
  drafts: PreferenceDraft[]
  loading?: boolean
  busy?: boolean
  onClose: () => void
  onLoad: (draft: PreferenceDraft) => void
  onDownload: (draft: PreferenceDraft) => void
  onDelete: (draft: PreferenceDraft) => void
}

function formatWhen(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function LoadDraftDialog({
  open,
  drafts,
  loading = false,
  busy = false,
  onClose,
  onLoad,
  onDownload,
  onDelete,
}: LoadDraftDialogProps) {
  return (
    <Modal
      open={open}
      title="Load preference draft"
      onClose={busy ? () => undefined : onClose}
      size="md"
      footer={
        <button type="button" className="btn" onClick={onClose} disabled={busy}>
          Close
        </button>
      }
    >
      <p className="load-draft-dialog__hint">
        Loading a draft replaces this term&apos;s Preferences board with the saved
        snapshot (offerings, Pref 1–2, notes, students, order). Export saves a
        portable JSON file on the server under <code>backup/preferences/</code>{' '}
        and downloads a copy to this browser, for Import on another FWMS server.
      </p>

      {loading ? <p className="load-draft-dialog__empty">Loading drafts…</p> : null}

      {!loading && drafts.length === 0 ? (
        <p className="load-draft-dialog__empty">No drafts saved for this term yet.</p>
      ) : null}

      {!loading && drafts.length > 0 ? (
        <ul className="load-draft-dialog__list">
          {drafts.map((draft) => (
            <li key={draft.id} className="load-draft-dialog__item">
              <div className="load-draft-dialog__meta">
                <strong>{draft.name}</strong>
                <span>
                  {draft.row_count} course{draft.row_count === 1 ? '' : 's'} ·{' '}
                  {formatWhen(draft.updated_at)}
                </span>
              </div>
              <div className="load-draft-dialog__actions">
                <button
                  type="button"
                  className="btn btn--primary"
                  disabled={busy}
                  onClick={() => onLoad(draft)}
                >
                  Load
                </button>
                <button
                  type="button"
                  className="btn"
                  disabled={busy}
                  onClick={() => onDownload(draft)}
                >
                  Export
                </button>
                <button
                  type="button"
                  className="btn btn--danger-ghost"
                  disabled={busy}
                  onClick={() => onDelete(draft)}
                >
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      ) : null}
    </Modal>
  )
}
