import { useEffect } from 'react'
import './Toast.css'

export type ToastTone = 'info' | 'success' | 'danger'

export type ToastItem = {
  id: string
  title: string
  description?: string
  tone: ToastTone
  durationMs: number
}

type ToastViewportProps = {
  toasts: ToastItem[]
  onDismiss: (id: string) => void
}

export function ToastViewport({ toasts, onDismiss }: ToastViewportProps) {
  return (
    <div className="toast-viewport" aria-live="polite" aria-relevant="additions">
      {toasts.map((toast) => (
        <ToastCard key={toast.id} toast={toast} onDismiss={onDismiss} />
      ))}
    </div>
  )
}

type ToastCardProps = {
  toast: ToastItem
  onDismiss: (id: string) => void
}

function ToastCard({ toast, onDismiss }: ToastCardProps) {
  useEffect(() => {
    const timer = window.setTimeout(() => onDismiss(toast.id), toast.durationMs)
    return () => window.clearTimeout(timer)
  }, [toast.id, toast.durationMs, onDismiss])

  return (
    <div className={`toast toast--${toast.tone}`} role="status">
      <div className="toast__body">
        <p className="toast__title">{toast.title}</p>
        {toast.description ? (
          <p className="toast__description">{toast.description}</p>
        ) : null}
      </div>
      <button
        type="button"
        className="btn btn--icon toast__close"
        aria-label="Dismiss notification"
        onClick={() => onDismiss(toast.id)}
      >
        ×
      </button>
    </div>
  )
}
