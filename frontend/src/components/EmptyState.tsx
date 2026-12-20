import type { ReactNode } from 'react'
import './EmptyState.css'

type EmptyStateProps = {
  title?: string
  description?: string
  action?: ReactNode
  compact?: boolean
}

export function EmptyState({
  title,
  description,
  action,
  compact = false,
}: EmptyStateProps) {
  return (
    <div
      className={`empty-state${compact ? ' empty-state--compact' : ''}`}
      role="status"
    >
      {title ? <h3 className="empty-state__title">{title}</h3> : null}
      {description ? (
        <p className="empty-state__description">{description}</p>
      ) : null}
      {action ? <div className="empty-state__action">{action}</div> : null}
    </div>
  )
}
