import {
  memo,
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
} from 'react'
import { createPortal } from 'react-dom'
import { departmentBadgeModifier } from '@/components/DepartmentBadge'
import './AssigneeCombobox.css'

export type AssigneeComboboxOption = {
  value: string
  label: string
  departmentCode?: string | null
}

type AssigneeComboboxProps = {
  value: string
  options: AssigneeComboboxOption[]
  onChange: (value: string) => void
  disabled?: boolean
  /** Compact trigger for Preferences board cells. */
  compact?: boolean
  label?: string
  /** Shown when value is empty (form fields). */
  placeholder?: string
  error?: string
  hint?: string
  id?: string
  className?: string
  'aria-label'?: string
  title?: string
}

const MAX_VISIBLE = 80

/** Strip honorifics so "Ahmed" matches "Mr. Ahmed …". */
function searchableLabel(label: string): string {
  return label
    .toLowerCase()
    .replace(/\b(mr|mrs|ms|miss|dr|prof|engr|eng)\.?\s+/g, ' ')
    .replace(/[—–]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function optionMatches(option: AssigneeComboboxOption, query: string): boolean {
  if (!query) {
    return true
  }
  const label = option.label.toLowerCase()
  if (label.includes(query)) {
    return true
  }
  const stripped = searchableLabel(option.label)
  if (stripped.includes(query)) {
    return true
  }
  const tokens = query.split(/\s+/).filter(Boolean)
  if (
    tokens.length > 1 &&
    tokens.every((token) => label.includes(token) || stripped.includes(token))
  ) {
    return true
  }
  const dept = option.departmentCode?.toLowerCase()
  return Boolean(dept && dept.includes(query))
}

function deptClass(departmentCode: string | null | undefined): string {
  if (!departmentCode) {
    return ''
  }
  return `assignee-combobox__trigger--dept-${departmentBadgeModifier(departmentCode)}`
}

export const AssigneeCombobox = memo(function AssigneeCombobox({
  value,
  options,
  onChange,
  disabled = false,
  compact = false,
  label,
  placeholder,
  error,
  hint,
  id,
  className,
  'aria-label': ariaLabel,
  title,
}: AssigneeComboboxProps) {
  const listboxId = useId()
  const generatedId = useId()
  const inputId = id ?? generatedId
  const errorId = error ? `${inputId}-error` : undefined
  const hintId = hint && !error ? `${inputId}-hint` : undefined
  const rootRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const filterRef = useRef<HTMLInputElement>(null)
  const optionsRef = useRef<HTMLDivElement>(null)
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [highlightIndex, setHighlightIndex] = useState(0)
  const [menuStyle, setMenuStyle] = useState<CSSProperties>({})

  const selected = useMemo(
    () => options.find((option) => option.value === value) ?? null,
    [options, value],
  )

  const filtered = useMemo(() => {
    const normalized = query.trim().toLowerCase()
    if (!normalized) {
      return options
    }
    return options.filter((option) => optionMatches(option, normalized))
  }, [options, query])

  const visible = filtered.length > MAX_VISIBLE ? filtered.slice(0, MAX_VISIBLE) : filtered

  const updateMenuPosition = useCallback(() => {
    const trigger = triggerRef.current
    if (!trigger) {
      return
    }
    const rect = trigger.getBoundingClientRect()
    const viewportPad = 8
    const preferredWidth = Math.max(rect.width, compact ? 16 * 16 : rect.width)
    const maxLeft = window.innerWidth - preferredWidth - viewportPad
    const left = Math.max(viewportPad, Math.min(rect.left, maxLeft))
    const spaceBelow = window.innerHeight - rect.bottom - viewportPad
    const spaceAbove = rect.top - viewportPad
    const openUp = spaceBelow < 220 && spaceAbove > spaceBelow
    const maxHeight = Math.min(280, openUp ? spaceAbove : spaceBelow)

    setMenuStyle({
      position: 'fixed',
      left,
      width: preferredWidth,
      maxHeight,
      ...(openUp
        ? { bottom: window.innerHeight - rect.top + 4 }
        : { top: rect.bottom + 4 }),
    })
  }, [compact])

  const close = useCallback(() => {
    setOpen(false)
    setQuery('')
    setHighlightIndex(0)
  }, [])

  const openMenu = useCallback(() => {
    if (disabled) {
      return
    }
    setQuery('')
    const selectedIndex = options.findIndex((option) => option.value === value)
    setHighlightIndex(selectedIndex >= 0 ? selectedIndex : 0)
    setOpen(true)
  }, [disabled, options, value])

  const selectOption = useCallback(
    (next: string) => {
      onChange(next)
      close()
      triggerRef.current?.focus({ preventScroll: true })
    },
    [close, onChange],
  )

  useEffect(() => {
    if (!open) {
      return
    }
    updateMenuPosition()
    const frame = window.requestAnimationFrame(() => {
      filterRef.current?.focus({ preventScroll: true })
      filterRef.current?.select()
    })

    function onPointerDown(event: MouseEvent) {
      const target = event.target as Node
      if (rootRef.current?.contains(target)) {
        return
      }
      const menu = document.getElementById(listboxId)
      if (menu?.contains(target)) {
        return
      }
      close()
    }

    function onReposition() {
      updateMenuPosition()
    }

    document.addEventListener('mousedown', onPointerDown)
    window.addEventListener('resize', onReposition)
    window.addEventListener('scroll', onReposition, true)
    return () => {
      window.cancelAnimationFrame(frame)
      document.removeEventListener('mousedown', onPointerDown)
      window.removeEventListener('resize', onReposition)
      window.removeEventListener('scroll', onReposition, true)
    }
  }, [close, listboxId, open, updateMenuPosition])

  useEffect(() => {
    if (!open) {
      return
    }
    setHighlightIndex((current) => {
      if (visible.length === 0) {
        return 0
      }
      return Math.min(current, visible.length - 1)
    })
  }, [open, visible.length])

  useEffect(() => {
    if (!open) {
      return
    }
    const container = optionsRef.current
    const active = document.getElementById(
      `${listboxId}-opt-${visible[highlightIndex]?.value || 'none'}`,
    )
    if (!container || !active) {
      return
    }
    // Scroll only inside the options list — never the page.
    const containerRect = container.getBoundingClientRect()
    const activeRect = active.getBoundingClientRect()
    if (activeRect.bottom > containerRect.bottom) {
      container.scrollTop += activeRect.bottom - containerRect.bottom
    } else if (activeRect.top < containerRect.top) {
      container.scrollTop -= containerRect.top - activeRect.top
    }
  }, [highlightIndex, listboxId, open, visible])

  function handleTriggerKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (disabled) {
      return
    }
    if (event.key === 'ArrowDown' || event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      openMenu()
    }
  }

  function handleFilterKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Escape') {
      event.preventDefault()
      close()
      triggerRef.current?.focus({ preventScroll: true })
      return
    }
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setHighlightIndex((current) =>
        visible.length === 0 ? 0 : Math.min(current + 1, visible.length - 1),
      )
      return
    }
    if (event.key === 'ArrowUp') {
      event.preventDefault()
      setHighlightIndex((current) => Math.max(current - 1, 0))
      return
    }
    if (event.key === 'Enter') {
      event.preventDefault()
      const option = visible[highlightIndex]
      if (option) {
        selectOption(option.value)
      }
    }
  }

  const isEmpty = !selected
  const displayLabel = selected?.label ?? placeholder ?? '— Unassigned —'
  const triggerDeptClass = deptClass(selected?.departmentCode)
  const rootClass = [
    'assignee-combobox',
    compact ? 'assignee-combobox--compact' : 'assignee-combobox--field',
    open ? 'assignee-combobox--open' : '',
    error ? 'assignee-combobox--error' : '',
    className ?? '',
  ]
    .filter(Boolean)
    .join(' ')

  const menu = open
    ? createPortal(
        <div
          id={listboxId}
          className="assignee-combobox__menu"
          style={menuStyle}
          role="listbox"
          aria-label={ariaLabel ?? label ?? 'Assignee'}
        >
          <div className="assignee-combobox__filter-wrap">
            <input
              ref={filterRef}
              className="assignee-combobox__filter"
              type="search"
              value={query}
              placeholder="Search name…"
              aria-label="Filter assignees"
              autoComplete="off"
              onChange={(event) => {
                setQuery(event.target.value)
                setHighlightIndex(0)
              }}
              onKeyDown={handleFilterKeyDown}
            />
          </div>
          <div ref={optionsRef} className="assignee-combobox__options">
            {visible.length === 0 ? (
              <p className="assignee-combobox__empty">No matches.</p>
            ) : (
              visible.map((option, index) => {
                const active = index === highlightIndex
                const isSelected = option.value === value
                return (
                  <button
                    key={option.value || '__unassigned'}
                    id={`${listboxId}-opt-${option.value || 'none'}`}
                    type="button"
                    role="option"
                    aria-selected={isSelected}
                    className={[
                      'assignee-combobox__option',
                      active ? 'assignee-combobox__option--active' : '',
                      isSelected ? 'assignee-combobox__option--selected' : '',
                    ]
                      .filter(Boolean)
                      .join(' ')}
                    onMouseEnter={() => setHighlightIndex(index)}
                    onMouseDown={(event) => {
                      event.preventDefault()
                    }}
                    onClick={() => selectOption(option.value)}
                  >
                    <span className="assignee-combobox__option-label">{option.label}</span>
                    {option.departmentCode ? (
                      <span className="assignee-combobox__option-dept">
                        {option.departmentCode}
                      </span>
                    ) : null}
                  </button>
                )
              })
            )}
            {filtered.length > MAX_VISIBLE ? (
              <p className="assignee-combobox__empty">
                Showing {MAX_VISIBLE} of {filtered.length}. Keep typing to narrow.
              </p>
            ) : null}
          </div>
        </div>,
        document.body,
      )
    : null

  return (
    <div ref={rootRef} className={rootClass}>
      {label ? (
        <label className="assignee-combobox__label" htmlFor={inputId}>
          {label}
        </label>
      ) : null}
      <button
        ref={triggerRef}
        id={inputId}
        type="button"
        className={[
          'assignee-combobox__trigger',
          compact ? 'assignee-combobox__trigger--compact' : '',
          error ? 'assignee-combobox__trigger--error' : '',
          triggerDeptClass,
        ]
          .filter(Boolean)
          .join(' ')}
        disabled={disabled}
        title={title ?? displayLabel}
        aria-label={ariaLabel ?? label}
        aria-invalid={Boolean(error)}
        aria-describedby={[errorId, hintId].filter(Boolean).join(' ') || undefined}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-controls={open ? listboxId : undefined}
        onClick={() => {
          if (open) {
            close()
          } else {
            openMenu()
          }
        }}
        onKeyDown={handleTriggerKeyDown}
      >
        <span
          className={[
            'assignee-combobox__value',
            isEmpty && placeholder ? 'assignee-combobox__value--placeholder' : '',
          ]
            .filter(Boolean)
            .join(' ')}
        >
          {displayLabel}
        </span>
        <span className="assignee-combobox__chevron" aria-hidden="true" />
      </button>
      {hint && !error ? (
        <span id={hintId} className="assignee-combobox__hint">
          {hint}
        </span>
      ) : null}
      {error ? (
        <span id={errorId} className="assignee-combobox__error" role="alert">
          {error}
        </span>
      ) : null}
      {menu}
    </div>
  )
})
