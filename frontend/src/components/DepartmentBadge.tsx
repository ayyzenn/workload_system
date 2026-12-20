import type { ReactNode } from 'react'

const KNOWN_CODES = new Set(['CS', 'SH', 'EE_CE', 'SE', 'AI'])

export function departmentBadgeModifier(code: string | null | undefined): string {
  const normalized = (code ?? '').trim().toUpperCase()
  if (KNOWN_CODES.has(normalized)) {
    return normalized
  }
  return 'default'
}

type DepartmentBadgeProps = {
  code: string | null | undefined
  name?: string | null
  /** When true, show name then the code badge. */
  showName?: boolean
  fallback?: ReactNode
}

/** Colored department code chip (CS teal / SH amber / EE_CE blue). */
export function DepartmentBadge({
  code,
  name,
  showName = false,
  fallback = '—',
}: DepartmentBadgeProps) {
  const label = (code ?? '').trim()
  if (!label && !name) {
    return <>{fallback}</>
  }

  const modifier = departmentBadgeModifier(label || null)
  const badge = label ? (
    <span className={`dept-badge dept-badge--${modifier}`}>{label}</span>
  ) : null

  if (!showName) {
    return badge ?? <>{fallback}</>
  }

  return (
    <span className="dept-badge-cell">
      {name ? <span className="dept-badge-cell__name">{name}</span> : null}
      {badge}
    </span>
  )
}
