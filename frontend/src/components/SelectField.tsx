import type { SelectHTMLAttributes } from 'react'
import './SelectField.css'

export type SelectFieldOption = {
  value: string
  label: string
}

type SelectFieldProps = {
  label: string
  error?: string
  hint?: string
  options: SelectFieldOption[]
  placeholder?: string
} & SelectHTMLAttributes<HTMLSelectElement>

export function SelectField({
  id,
  label,
  error,
  hint,
  options,
  placeholder,
  className,
  ...selectProps
}: SelectFieldProps) {
  const fieldId = id ?? selectProps.name
  const errorId = error && fieldId ? `${fieldId}-error` : undefined
  const hintId = hint && fieldId ? `${fieldId}-hint` : undefined
  // If an option already uses "", a hidden placeholder with the same value
  // steals the display label (e.g. "All" → "Select department").
  const hasEmptyValueOption = options.some((option) => option.value === '')
  const showPlaceholder = Boolean(placeholder) && !hasEmptyValueOption

  return (
    <label className={`select-field${className ? ` ${className}` : ''}`} htmlFor={fieldId}>
      <span className="select-field__label">{label}</span>
      <select
        id={fieldId}
        className={`select-field__input${error ? ' select-field__input--error' : ''}`}
        aria-invalid={Boolean(error)}
        aria-describedby={[errorId, hintId].filter(Boolean).join(' ') || undefined}
        {...selectProps}
      >
        {showPlaceholder ? (
          <option value="" disabled hidden>
            {placeholder}
          </option>
        ) : null}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      {hint && !error ? (
        <span id={hintId} className="select-field__hint">
          {hint}
        </span>
      ) : null}
      {error ? (
        <span id={errorId} className="select-field__error" role="alert">
          {error}
        </span>
      ) : null}
    </label>
  )
}
