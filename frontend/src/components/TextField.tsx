import type { InputHTMLAttributes } from 'react'
import './TextField.css'

type TextFieldProps = {
  label: string
  error?: string
  hint?: string
} & InputHTMLAttributes<HTMLInputElement>

export function TextField({
  id,
  label,
  error,
  hint,
  className,
  ...inputProps
}: TextFieldProps) {
  const fieldId = id ?? inputProps.name
  const errorId = error && fieldId ? `${fieldId}-error` : undefined
  const hintId = hint && fieldId ? `${fieldId}-hint` : undefined

  return (
    <label className={`text-field${className ? ` ${className}` : ''}`} htmlFor={fieldId}>
      <span className="text-field__label">{label}</span>
      <input
        id={fieldId}
        className={`text-field__input${error ? ' text-field__input--error' : ''}`}
        aria-invalid={Boolean(error)}
        aria-describedby={[errorId, hintId].filter(Boolean).join(' ') || undefined}
        {...inputProps}
      />
      {hint && !error ? (
        <span id={hintId} className="text-field__hint">
          {hint}
        </span>
      ) : null}
      {error ? (
        <span id={errorId} className="text-field__error" role="alert">
          {error}
        </span>
      ) : null}
    </label>
  )
}
