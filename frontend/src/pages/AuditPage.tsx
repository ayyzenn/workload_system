import { useEffect, useMemo, useState } from 'react'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { PageHeader } from '@/components/PageHeader'
import { Pagination } from '@/components/Pagination'
import { SearchBar } from '@/components/SearchBar'
import { useDebouncedValue } from '@/hooks/useDebouncedValue'
import { useAuditList } from '@/hooks/useAudit'
import type { AuditLog } from '@/services'
import { isGenericClientName } from '@/utils/clientIdentity'
import './AuditPage.css'

const PAGE_SIZE = 25

export function AuditPage() {
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search.trim(), 300)
  const [page, setPage] = useState(1)

  useEffect(() => {
    setPage(1)
  }, [debouncedSearch])

  const listQuery = useAuditList({
    skip: (page - 1) * PAGE_SIZE,
    limit: PAGE_SIZE,
    q: debouncedSearch || undefined,
  })

  const items = listQuery.data?.items ?? []
  const total = listQuery.data?.total ?? 0
  // Spinner only on the true first load — never on interval / SSE / focus refetch.
  const isInitialLoading = listQuery.isLoading && !listQuery.isPlaceholderData

  const latestLabel = useMemo(() => {
    const first = items[0]
    if (!first) {
      return '—'
    }
    return formatRelativeDay(first.occurred_at)
  }, [items])

  return (
    <section className="audit-page">
      <PageHeader
        title="Audit"
        description="Chronological log of imports, assignments, drafts, and exports."
      />

      <div className="info-card-grid">
        <article className="info-card surface">
          <p className="info-card__eyebrow">Trail</p>
          <h3 className="info-card__title">Events</h3>
          <p className="info-card__body">
            {debouncedSearch
              ? 'Matching your current search.'
              : 'Total recorded activity in the system.'}
          </p>
          <p className="info-card__value">
            {listQuery.data ? total : '—'}
          </p>
        </article>

        <article className="info-card surface">
          <p className="info-card__eyebrow">Recency</p>
          <h3 className="info-card__title">Latest</h3>
          <p className="info-card__body">
            When the newest event on this page occurred.
          </p>
          <p className="info-card__value audit-page__latest">{latestLabel}</p>
        </article>

        <article className="info-card surface">
          <p className="info-card__eyebrow">Filter</p>
          <h3 className="info-card__title">Search</h3>
          <p className="info-card__body">
            Find events by message, action, actor, or IP.
          </p>
          <div className="info-card__action">
            <SearchBar
              name="audit-search"
              label="Search"
              placeholder="Search messages, actors, or IPs"
              value={search}
              onChange={setSearch}
            />
          </div>
        </article>
      </div>

      <div className="audit-page__section">
        <div className="audit-page__section-head">
          <h3>Activity</h3>
          <p>Newest events first. Open an entry’s timestamp for the full date.</p>
        </div>

        <div className="audit-panel surface">
          {isInitialLoading ? <LoadingSpinner label="Loading audit trail…" /> : null}

          {listQuery.isError ? (
            <ErrorState
              title="Unable to load audit trail"
              error={listQuery.error}
              onRetry={() => {
                void listQuery.refetch()
              }}
            />
          ) : null}

          {!isInitialLoading && !listQuery.isError ? (
            <>
              {items.length === 0 ? (
                <EmptyState
                  title="No audit events yet"
                  description={
                    debouncedSearch
                      ? 'No events match your search.'
                      : 'Import a workbook, generate a workload, or save an assignment to start the trail.'
                  }
                />
              ) : (
                <ol className="audit-timeline">
                  {items.map((item) => {
                    const stamp = formatAuditStamp(item.occurred_at)
                    const tone = actionTone(item.action)
                    const who = formatActorWho(item)
                    return (
                      <li key={item.id} className="audit-timeline__item">
                        <time
                          className="audit-timeline__time"
                          dateTime={item.occurred_at}
                          title={new Date(item.occurred_at).toLocaleString()}
                        >
                          <span className="audit-timeline__day">{stamp.day}</span>
                          <span className="audit-timeline__clock">{stamp.time}</span>
                        </time>
                        <div className="audit-timeline__body">
                          <div className="audit-timeline__header">
                            <p className="audit-timeline__message">{item.message}</p>
                            <span
                              className={`audit-timeline__tone audit-timeline__tone--${tone}`}
                            >
                              {toneLabel(tone)}
                            </span>
                          </div>
                          <p className="audit-timeline__who" title={who.title}>
                            {who.primary}
                          </p>
                          <p className="audit-timeline__meta">
                            <span className="audit-timeline__chip">
                              {formatAction(item.action)}
                            </span>
                            {item.entity_type ? (
                              <span className="audit-timeline__chip">
                                {item.entity_type}
                                {item.entity_id != null ? ` #${item.entity_id}` : ''}
                              </span>
                            ) : null}
                          </p>
                          {item.details ? <AuditDetails details={item.details} /> : null}
                        </div>
                      </li>
                    )
                  })}
                </ol>
              )}

              <div className="audit-panel__footer">
                <Pagination
                  page={page}
                  pageSize={PAGE_SIZE}
                  total={total}
                  onPageChange={setPage}
                  // Only block while swapping page/search (placeholder), not silent refetch.
                  disabled={listQuery.isFetching && listQuery.isPlaceholderData}
                />
              </div>
            </>
          ) : null}
        </div>
      </div>
    </section>
  )
}

type AuditChange = {
  field?: string
  label?: string
  old?: unknown
  new?: unknown
}

function AuditDetails({ details }: { details: Record<string, unknown> }) {
  const changes = parseChanges(details)
  if (changes.length > 0) {
    return (
      <ul className="audit-timeline__changes">
        {changes.map((change) => {
          const label = (change.label || change.field || 'FIELD').toString()
          return (
            <li key={`${label}-${String(change.old)}-${String(change.new)}`}>
              <span className="audit-timeline__change-label">{label}</span>
              <span className="audit-timeline__change-values">
                <span className="audit-timeline__change-old">
                  {formatDetailValue(change.old)}
                </span>
                <span className="audit-timeline__change-arrow" aria-hidden="true">
                  →
                </span>
                <span className="audit-timeline__change-new">
                  {formatDetailValue(change.new)}
                </span>
              </span>
            </li>
          )
        })}
      </ul>
    )
  }

  const entries = Object.entries(details).filter(
    ([key, value]) =>
      key !== 'changes' &&
      key !== 'diff' &&
      value !== null &&
      value !== undefined &&
      value !== '',
  )
  if (entries.length === 0) {
    return null
  }
  return (
    <dl className="audit-timeline__details">
      {entries.slice(0, 8).map(([key, value]) => (
        <div key={key}>
          <dt>{key.replace(/_/g, ' ')}</dt>
          <dd>{formatDetailValue(value)}</dd>
        </div>
      ))}
    </dl>
  )
}

function parseChanges(details: Record<string, unknown>): AuditChange[] {
  const raw = details.changes
  if (Array.isArray(raw)) {
    return raw.filter(
      (item): item is AuditChange =>
        item != null && typeof item === 'object' && !Array.isArray(item),
    )
  }
  const diff = details.diff
  if (diff && typeof diff === 'object' && !Array.isArray(diff)) {
    return Object.entries(diff as Record<string, unknown>).map(([label, value]) => {
      if (typeof value === 'string' && value.includes(' → ')) {
        const [oldPart, ...rest] = value.split(' → ')
        return { label, old: oldPart, new: rest.join(' → ') }
      }
      return { label, old: '—', new: value }
    })
  }
  return []
}

function formatActorWho(item: AuditLog): { primary: string; title: string } {
  const parts: string[] = []
  if (item.actor_ip) {
    parts.push(item.actor_ip)
  }
  // Only append a device name when the user customized it (skip legacy LAN-* / "This device").
  if (item.actor_label && !isGenericClientName(item.actor_label)) {
    if (!item.actor_ip || item.actor_label !== item.actor_ip) {
      parts.push(item.actor_label)
    }
  }
  if (parts.length > 0) {
    const primary = parts.join(' · ')
    return { primary, title: item.actor && item.actor !== primary ? item.actor : primary }
  }
  if (item.actor && item.actor !== 'system') {
    // Strip legacy "IP · LAN-{host}" noise from older actor strings.
    const cleaned = scrubLegacyActor(item.actor)
    return { primary: cleaned, title: item.actor }
  }
  return { primary: 'system', title: 'system' }
}

function scrubLegacyActor(actor: string): string {
  const match = actor.match(/^(\d{1,3}(?:\.\d{1,3}){3})\s*·\s*(.+)$/)
  if (!match) {
    return actor
  }
  const [, ip, label] = match
  if (isGenericClientName(label)) {
    return ip
  }
  return actor
}

type ActionTone = 'create' | 'update' | 'delete' | 'export' | 'other'

function actionTone(action: string): ActionTone {
  const lower = action.toLowerCase()
  if (lower.includes('delete') || lower.includes('remove') || lower.includes('reset')) {
    return 'delete'
  }
  if (lower.includes('create') || lower.includes('add') || lower.includes('import')) {
    return 'create'
  }
  if (lower.includes('export') || lower.includes('generate')) {
    return 'export'
  }
  if (
    lower.includes('update') ||
    lower.includes('save') ||
    lower.includes('assign') ||
    lower.includes('load')
  ) {
    return 'update'
  }
  return 'other'
}

function toneLabel(tone: ActionTone): string {
  switch (tone) {
    case 'create':
      return 'Created'
    case 'update':
      return 'Updated'
    case 'delete':
      return 'Removed'
    case 'export':
      return 'Export'
    default:
      return 'Event'
  }
}

function formatAuditStamp(value: string): { day: string; time: string } {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return { day: value, time: '' }
  }
  return {
    day: formatRelativeDay(value),
    time: date.toLocaleTimeString(undefined, {
      hour: 'numeric',
      minute: '2-digit',
    }),
  }
}

function formatRelativeDay(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }

  const now = new Date()
  const startToday = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  const startThat = new Date(date.getFullYear(), date.getMonth(), date.getDate())
  const diffDays = Math.round(
    (startToday.getTime() - startThat.getTime()) / (24 * 60 * 60 * 1000),
  )

  if (diffDays === 0) {
    return 'Today'
  }
  if (diffDays === 1) {
    return 'Yesterday'
  }
  return date.toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
  })
}

function formatAction(action: string): string {
  return action.replace(/\./g, ' · ')
}

function formatDetailValue(value: unknown): string {
  if (value === null || value === undefined) {
    return '—'
  }
  if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
    return String(value)
  }
  try {
    return JSON.stringify(value)
  } catch {
    return String(value)
  }
}
