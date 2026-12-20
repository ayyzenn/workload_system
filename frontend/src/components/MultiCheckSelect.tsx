import { useEffect, useId, useMemo, useRef, useState } from 'react'
import './MultiCheckSelect.css'

export type MultiCheckSelectOption = {
  value: string
  label: string
}

type MultiCheckSelectProps = {
  label: string
  options: MultiCheckSelectOption[]
  values: string[]
  onChange: (values: string[]) => void
  allLabel?: string
  className?: string
  disabled?: boolean
}

export function MultiCheckSelect({
  label,
  options,
  values,
  onChange,
  allLabel = 'All',
  className,
  disabled = false,
}: MultiCheckSelectProps) {
  const fieldId = useId()
  const rootRef = useRef<HTMLDivElement>(null)
  const [open, setOpen] = useState(false)
  const selected = useMemo(() => new Set(values), [values])

  useEffect(() => {
    if (!open) {
      return
    }
    function onPointerDown(event: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setOpen(false)
      }
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setOpen(false)
      }
    }
    document.addEventListener('mousedown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('mousedown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [open])

  const summary = useMemo(() => {
    if (values.length === 0) {
      return allLabel
    }
    if (values.length === 1) {
      return options.find((option) => option.value === values[0])?.label ?? values[0]
    }
    if (values.length <= 3) {
      return values
        .map(
          (value) =>
            options.find((option) => option.value === value)?.label ?? value,
        )
        .join(', ')
    }
    return `${values.length} selected`
  }, [allLabel, options, values])

  function toggle(value: string) {
    const next = new Set(selected)
    if (next.has(value)) {
      next.delete(value)
    } else {
      next.add(value)
    }
    onChange(Array.from(next))
  }

  return (
    <div
      ref={rootRef}
      className={`multi-check-select${className ? ` ${className}` : ''}${
        disabled ? ' multi-check-select--disabled' : ''
      }`}
    >
      <span className="multi-check-select__label" id={`${fieldId}-label`}>
        {label}
      </span>
      <button
        type="button"
        id={fieldId}
        className="multi-check-select__trigger"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-labelledby={`${fieldId}-label`}
        disabled={disabled || options.length === 0}
        onClick={() => setOpen((current) => !current)}
      >
        <span className="multi-check-select__summary">{summary}</span>
      </button>
      {open ? (
        <div
          className="multi-check-select__menu"
          role="listbox"
          aria-multiselectable="true"
          aria-labelledby={`${fieldId}-label`}
        >
          <label className="multi-check-select__option">
            <input
              type="checkbox"
              checked={values.length === 0}
              onChange={() => onChange([])}
            />
            <span>{allLabel}</span>
          </label>
          {options.map((option) => (
            <label key={option.value} className="multi-check-select__option">
              <input
                type="checkbox"
                checked={selected.has(option.value)}
                onChange={() => toggle(option.value)}
              />
              <span>{option.label}</span>
            </label>
          ))}
        </div>
      ) : null}
    </div>
  )
}
