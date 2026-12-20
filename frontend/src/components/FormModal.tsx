import { useId, type FormEvent, type ReactNode } from 'react'
import { Modal } from '@/components/Modal'
import './FormModal.css'

type FormModalProps = {
  open: boolean
  title: string
  onClose: () => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void | Promise<void>
  children: ReactNode
  busy?: boolean
  submitLabel?: string
  busyLabel?: string
  cancelLabel?: string
  formError?: string | null
  formClassName?: string
  size?: 'sm' | 'md'
}

export function FormModal({
  open,
  title,
  onClose,
  onSubmit,
  children,
  busy = false,
  submitLabel = 'Save',
  busyLabel = 'Saving…',
  cancelLabel = 'Cancel',
  formError = null,
  formClassName = 'form-modal__form',
  size = 'md',
}: FormModalProps) {
  const formId = useId()

  return (
    <Modal
      open={open}
      title={title}
      onClose={busy ? () => undefined : onClose}
      size={size}
      footer={
        <>
          <button type="button" className="btn" onClick={onClose} disabled={busy}>
            {cancelLabel}
          </button>
          <button
            type="submit"
            form={formId}
            className="btn btn--primary"
            disabled={busy}
          >
            {busy ? busyLabel : submitLabel}
          </button>
        </>
      }
    >
      <form
        id={formId}
        className={formClassName}
        onSubmit={(event) => {
          void onSubmit(event)
        }}
      >
        {formError ? (
          <p className="form-modal__error" role="alert">
            {formError}
          </p>
        ) : null}
        {children}
      </form>
    </Modal>
  )
}
