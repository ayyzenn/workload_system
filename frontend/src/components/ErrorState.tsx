import { getErrorMessage, isApiError } from '@/services'
import './ErrorState.css'

type ErrorStateProps = {
  error: unknown
  title?: string
  onRetry?: () => void
  /** When false, hide the raw API error code (e.g. validation_error). Default true. */
  showCode?: boolean
}

export function ErrorState({
  error,
  title = 'Something went wrong',
  onRetry,
  showCode = true,
}: ErrorStateProps) {
  const message = getErrorMessage(error)
  const code = isApiError(error) ? error.code : undefined
  // validation_error is rarely useful to end users as a "Code:" line.
  const displayCode =
    showCode && code && code !== 'validation_error' ? code : undefined

  return (
    <div className="error-state surface surface--compact" role="alert">
      <h3 className="error-state__title">{title}</h3>
      <p className="error-state__message">{message}</p>
      {displayCode ? <p className="error-state__code">Code: {displayCode}</p> : null}
      {onRetry ? (
        <button type="button" className="btn btn--muted error-state__retry" onClick={onRetry}>
          Retry
        </button>
      ) : null}
    </div>
  )
}
