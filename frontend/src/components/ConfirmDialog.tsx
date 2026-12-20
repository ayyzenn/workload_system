import { Modal } from '@/components/Modal'
import './ConfirmDialog.css'

type ConfirmDialogProps = {
  open: boolean
  title: string
  message: string
  confirmLabel?: string
  cancelLabel?: string
  danger?: boolean
  busy?: boolean
  requireAdminToken?: boolean
  adminToken?: string
  onAdminTokenChange?: (value: string) => void
  onConfirm: () => void
  onCancel: () => void
}

export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  danger = false,
  busy = false,
  requireAdminToken = false,
  adminToken = '',
  onAdminTokenChange,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const tokenReady = !requireAdminToken || adminToken.trim().length > 0
  return (
    <Modal
      open={open}
      title={title}
      onClose={busy ? () => undefined : onCancel}
      size="sm"
      footer={
        <>
          <button
            type="button"
            className="btn"
            onClick={onCancel}
            disabled={busy}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            className={`btn ${danger ? 'btn--danger' : 'btn--primary'}`}
            onClick={onConfirm}
            disabled={busy || !tokenReady}
          >
            {busy ? 'Working…' : confirmLabel}
          </button>
        </>
      }
    >
      <p className="confirm-dialog__message">{message}</p>
      {requireAdminToken ? (
        <label className="confirm-dialog__token">
          <span className="confirm-dialog__token-label">Administrator token</span>
          <input
            type="password"
            autoComplete="off"
            spellCheck={false}
            value={adminToken}
            disabled={busy}
            onChange={(event) => onAdminTokenChange?.(event.target.value)}
            className="confirm-dialog__token-input"
          />
          <span className="confirm-dialog__token-hint">
            Server environment variable FWMS_ADMIN_TOKEN. Typed here for this
            request only — not saved in the browser.
          </span>
        </label>
      ) : null}
    </Modal>
  )
}
