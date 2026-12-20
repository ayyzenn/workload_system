import { useEffect, useId, useRef, useState, type ReactNode } from 'react'
import './PageHeader.css'

type PageHeaderProps = {
  title: string
  /** Shown in an info popover next to the title (not as a long subtitle). */
  description?: string
  actions?: ReactNode
}

export function PageHeader({ title, description, actions }: PageHeaderProps) {
  const [infoOpen, setInfoOpen] = useState(false)
  const infoRef = useRef<HTMLSpanElement>(null)
  const helpId = useId()

  useEffect(() => {
    if (!infoOpen) {
      return
    }
    function onPointerDown(event: MouseEvent) {
      if (infoRef.current && !infoRef.current.contains(event.target as Node)) {
        setInfoOpen(false)
      }
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setInfoOpen(false)
      }
    }
    document.addEventListener('mousedown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('mousedown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [infoOpen])

  return (
    <header className="page-header">
      <div className="page-header__text">
        <div className="page-header__title-row">
          <h2 className="page-header__title">{title}</h2>
          {description ? (
            <span className="page-header__info" ref={infoRef}>
              <button
                type="button"
                className="page-header__info-btn"
                aria-label={`About ${title}`}
                aria-expanded={infoOpen}
                aria-controls={helpId}
                title={`About ${title}`}
                onClick={() => setInfoOpen((open) => !open)}
              >
                i
              </button>
              {infoOpen ? (
                <div
                  id={helpId}
                  className="page-header__info-popover"
                  role="dialog"
                  aria-label={`About ${title}`}
                >
                  <p className="page-header__info-body">{description}</p>
                </div>
              ) : null}
            </span>
          ) : null}
        </div>
      </div>
      {actions ? <div className="page-header__actions">{actions}</div> : null}
    </header>
  )
}
