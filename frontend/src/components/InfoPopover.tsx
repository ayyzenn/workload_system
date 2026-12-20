import {
  useEffect,
  useId,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import './InfoPopover.css'

type InfoPopoverProps = {
  /** Accessible name for the trigger and dialog. */
  label: string
  title: string
  children: ReactNode
  align?: 'start' | 'end'
  className?: string
}

/** Small “i” control that opens a short explanation popover. */
export function InfoPopover({
  label,
  title,
  children,
  align = 'end',
  className,
}: InfoPopoverProps) {
  const [open, setOpen] = useState(false)
  const rootRef = useRef<HTMLSpanElement>(null)
  const dialogId = useId()

  useEffect(() => {
    if (!open) {
      return
    }
    function onPointerDown(event: MouseEvent) {
      const target = event.target as Node
      if (rootRef.current?.contains(target)) {
        return
      }
      setOpen(false)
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

  return (
    <span
      ref={rootRef}
      className={['info-popover', className].filter(Boolean).join(' ')}
    >
      <button
        type="button"
        className="info-popover__btn"
        aria-label={label}
        aria-expanded={open}
        aria-controls={dialogId}
        title={label}
        onClick={(event) => {
          event.stopPropagation()
          setOpen((current) => !current)
        }}
      >
        i
      </button>
      {open ? (
        <div
          id={dialogId}
          className={[
            'info-popover__panel',
            align === 'end' ? 'info-popover__panel--end' : '',
          ]
            .filter(Boolean)
            .join(' ')}
          role="dialog"
          aria-label={label}
        >
          <p className="info-popover__title">{title}</p>
          <div className="info-popover__body">{children}</div>
        </div>
      ) : null}
    </span>
  )
}
