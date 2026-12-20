import './LoadingSpinner.css'

type LoadingSpinnerProps = {
  label?: string
  /** Visually hide the label while keeping it for assistive tech. */
  labelHidden?: boolean
}

export function LoadingSpinner({
  label = 'Loading…',
  labelHidden = false,
}: LoadingSpinnerProps) {
  return (
    <div
      className="loading-spinner"
      role="status"
      aria-live="polite"
      aria-label={labelHidden ? label : undefined}
    >
      <span className="loading-spinner__dot" aria-hidden="true" />
      {labelHidden ? <span className="sr-only">{label}</span> : <span>{label}</span>}
    </div>
  )
}
