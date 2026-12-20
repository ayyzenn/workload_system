import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { InfoPopover } from '@/components/InfoPopover'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { PageHeader } from '@/components/PageHeader'
import { SelectField } from '@/components/SelectField'
import { useToast } from '@/context/ToastProvider'
import { useWorkingTerm } from '@/context/WorkingTermProvider'
import { useWorkloadGenerate } from '@/hooks/useWorkload'
import { useTermsList } from '@/hooks/useTerms'
import { getErrorMessage, workloadApi, type WorkloadUnassignedOffering } from '@/services'
import {
  COURSE_KIND_FILTER_OPTIONS,
  matchesCourseKindFilter,
  type CourseKindFilter,
} from '@/utils/courseKind'
import { downloadBlob } from '@/utils/downloadBlob'
import './UnassignedCoursesPage.css'

const GROUP_ALL = 'all'

type SortKey = 'title' | 'group' | 'credits' | 'batch'
type SortDir = 'asc' | 'desc'

function formatCredits(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) {
    return ''
  }
  return Number.isInteger(value) ? String(value) : String(value)
}

function offeringGroupLabel(group: string | null | undefined): string {
  if (group === 'repeat') {
    return 'Repeat'
  }
  if (group === 'ms_cs') {
    return 'MS (CS)'
  }
  if (group === 'ms_ds') {
    return 'MS (DS)'
  }
  if (group === 'graduate') {
    return 'MS (CS)'
  }
  if (group === 'regular') {
    return 'Regular'
  }
  return group?.trim() || '—'
}

function compareText(a: string, b: string): number {
  return a.localeCompare(b, undefined, { sensitivity: 'base', numeric: true })
}

function sortValue(
  item: WorkloadUnassignedOffering,
  key: SortKey,
): string | number {
  switch (key) {
    case 'title':
      return (item.course_title ?? '').trim()
    case 'group':
      return offeringGroupLabel(item.offering_group)
    case 'credits':
      return item.credit_hours ?? Number.NEGATIVE_INFINITY
    case 'batch':
      return (item.batch_label ?? '').trim()
  }
}

function SortableTh({
  label,
  column,
  sortKey,
  sortDir,
  onSort,
}: {
  label: string
  column: SortKey
  sortKey: SortKey | null
  sortDir: SortDir
  onSort: (column: SortKey) => void
}) {
  const active = sortKey === column
  const ariaSort = active
    ? sortDir === 'asc'
      ? 'ascending'
      : 'descending'
    : 'none'
  return (
    <th aria-sort={ariaSort}>
      <button
        type="button"
        className={`unassigned-page__sort-btn${
          active ? ' unassigned-page__sort-btn--active' : ''
        }`}
        onClick={() => onSort(column)}
      >
        <span>{label}</span>
        <span className="unassigned-page__sort-icon" aria-hidden="true">
          {active ? (sortDir === 'asc' ? '▲' : '▼') : '⇅'}
        </span>
      </button>
    </th>
  )
}

export function UnassignedCoursesPage() {
  const { pushToast } = useToast()
  const termsQuery = useTermsList()
  const terms = termsQuery.data?.items ?? []
  const { resolveDefaultTermId } = useWorkingTerm()
  const [termId, setTermId] = useState('')
  const [groupFilter, setGroupFilter] = useState(GROUP_ALL)
  const [kindFilter, setKindFilter] = useState<CourseKindFilter>('all')
  const [sortKey, setSortKey] = useState<SortKey | null>(null)
  const [sortDir, setSortDir] = useState<SortDir>('asc')
  const [exporting, setExporting] = useState(false)

  const effectiveTermId = useMemo(() => {
    if (termId) {
      return Number(termId)
    }
    return resolveDefaultTermId(terms)
  }, [termId, terms, resolveDefaultTermId])

  const workloadQuery = useWorkloadGenerate(effectiveTermId)

  const termOptions = useMemo(
    () =>
      terms.map((term) => ({
        value: String(term.id),
        label: term.name,
      })),
    [terms],
  )

  const offerings = useMemo(
    () => workloadQuery.data?.unassigned_offerings ?? [],
    [workloadQuery.data?.unassigned_offerings],
  )

  const kindScopedOfferings = useMemo(
    () =>
      offerings.filter((item) =>
        matchesCourseKindFilter(item.course_code, kindFilter),
      ),
    [offerings, kindFilter],
  )

  const filteredOfferings = useMemo(() => {
    if (groupFilter === GROUP_ALL) {
      return kindScopedOfferings
    }
    if (groupFilter === 'ms_cs') {
      return kindScopedOfferings.filter(
        (item) =>
          item.offering_group === 'ms_cs' || item.offering_group === 'graduate',
      )
    }
    return kindScopedOfferings.filter((item) => item.offering_group === groupFilter)
  }, [kindScopedOfferings, groupFilter])

  const sortedOfferings = useMemo(() => {
    if (sortKey == null) {
      return filteredOfferings
    }
    const direction = sortDir === 'asc' ? 1 : -1
    return [...filteredOfferings].sort((a, b) => {
      const left = sortValue(a, sortKey)
      const right = sortValue(b, sortKey)
      if (typeof left === 'number' && typeof right === 'number') {
        if (left === right) {
          return compareText(a.course_code ?? '', b.course_code ?? '')
        }
        return (left - right) * direction
      }
      const textCmp = compareText(String(left), String(right))
      if (textCmp !== 0) {
        return textCmp * direction
      }
      return compareText(a.course_code ?? '', b.course_code ?? '')
    })
  }, [filteredOfferings, sortKey, sortDir])

  const summary = useMemo(() => {
    const regular = kindScopedOfferings.filter(
      (item) => item.offering_group === 'regular',
    ).length
    const repeat = kindScopedOfferings.filter(
      (item) => item.offering_group === 'repeat',
    ).length
    const msCs = kindScopedOfferings.filter(
      (item) =>
        item.offering_group === 'ms_cs' || item.offering_group === 'graduate',
    ).length
    const msDs = kindScopedOfferings.filter(
      (item) => item.offering_group === 'ms_ds',
    ).length
    return {
      regular,
      repeat,
      msCs,
      msDs,
      total: kindScopedOfferings.length,
      all: offerings.length,
    }
  }, [kindScopedOfferings, offerings])

  const groupOptions = useMemo(
    () => [
      { value: GROUP_ALL, label: `All (${summary.total})` },
      { value: 'regular', label: `Regular (${summary.regular})` },
      { value: 'repeat', label: `Repeat (${summary.repeat})` },
      { value: 'ms_cs', label: `MS (CS) (${summary.msCs})` },
      { value: 'ms_ds', label: `MS (DS) (${summary.msDs})` },
    ],
    [summary],
  )

  function handleSort(column: SortKey) {
    if (sortKey === column) {
      setSortDir((dir) => (dir === 'asc' ? 'desc' : 'asc'))
      return
    }
    setSortKey(column)
    setSortDir('asc')
  }

  async function handleExportExcel() {
    if (effectiveTermId == null) {
      return
    }
    setExporting(true)
    try {
      const blob = await workloadApi.exportUnassignedExcel(effectiveTermId, {
        kind: kindFilter,
        offeringGroup: groupFilter === GROUP_ALL ? null : groupFilter,
      })
      const termName =
        terms.find((term) => term.id === effectiveTermId)?.name ??
        String(effectiveTermId)
      const parts = ['unassigned', termName]
      if (kindFilter !== 'all') {
        parts.push(kindFilter)
      }
      if (groupFilter !== GROUP_ALL) {
        parts.push(groupFilter)
      }
      downloadBlob(blob, `${parts.join('_').replace(/\s+/g, '_')}.xlsx`)
      pushToast({ tone: 'success', title: 'Excel exported' })
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Export failed',
        description: getErrorMessage(error),
      })
    } finally {
      setExporting(false)
    }
  }

  return (
    <section className="unassigned-page">
      <PageHeader
        title="Unassigned courses"
        description="Offerings still missing Preference 1 for the selected term. Assign faculty in Preferences to clear this list."
        actions={
          <>
            <div className="export-action">
              <button
                type="button"
                className="btn"
                disabled={
                  exporting ||
                  effectiveTermId == null ||
                  workloadQuery.isError ||
                  workloadQuery.isPending
                }
                onClick={() => {
                  void handleExportExcel()
                }}
              >
                {exporting ? 'Exporting…' : 'Export Excel'}
              </button>
              <InfoPopover label="About Export Excel" title="Export Excel">
                <ul>
                  <li>
                    Downloads unassigned offerings for the selected term using
                    the current Course kind and Group filters
                  </li>
                  <li>
                    Same list you see below — courses still missing Preference 1
                  </li>
                </ul>
              </InfoPopover>
            </div>
            <Link to="/preferences" className="btn btn--primary">
              Open Preferences
            </Link>
          </>
        }
      />

      <div className="info-card-grid">
        <article className="info-card surface">
          <p className="info-card__eyebrow">Filter</p>
          <h3 className="info-card__title">Term</h3>
          <p className="info-card__body">Choose the academic term to review.</p>
          <div className="info-card__action">
            <SelectField
              label="Term"
              value={effectiveTermId != null ? String(effectiveTermId) : ''}
              options={termOptions}
              placeholder={termsQuery.isPending ? 'Loading terms…' : 'Select term'}
              onChange={(event) => setTermId(event.target.value)}
            />
          </div>
        </article>

        <article
          className={`info-card surface${summary.total > 0 ? ' info-card--warning' : ''}`}
        >
          <p className="info-card__eyebrow">Coverage</p>
          <h3 className="info-card__title">Unassigned</h3>
          <p className="info-card__body">
            {workloadQuery.data
              ? `Missing Pref-1 in ${workloadQuery.data.term_name}.`
              : 'Loads after the term board is read.'}
          </p>
          <p className="info-card__value">
            {workloadQuery.data ? summary.total : '—'}
          </p>
        </article>

        <article className="info-card surface">
          <p className="info-card__eyebrow">Filter</p>
          <h3 className="info-card__title">Course kind</h3>
          <p className="info-card__body">
            Labs only, theory courses (no labs), or all.
          </p>
          <div className="info-card__action">
            <SelectField
              label="Course kind"
              value={kindFilter}
              options={COURSE_KIND_FILTER_OPTIONS}
              disabled={!workloadQuery.data}
              onChange={(event) =>
                setKindFilter(event.target.value as CourseKindFilter)
              }
            />
          </div>
        </article>

        <article className="info-card surface">
          <p className="info-card__eyebrow">Filter</p>
          <h3 className="info-card__title">Group</h3>
          <p className="info-card__body">
            Regular, Repeat, MS (CS), or MS (DS).
          </p>
          <div className="info-card__action">
            <SelectField
              label="Group"
              value={groupFilter}
              options={groupOptions}
              disabled={!workloadQuery.data}
              onChange={(event) => setGroupFilter(event.target.value)}
            />
          </div>
        </article>
      </div>

      {!termsQuery.isPending && terms.length === 0 ? (
        <EmptyState
          title="No terms yet"
          description="Create a term before reviewing unassigned courses."
        />
      ) : null}

      {termsQuery.isError ? (
        <ErrorState title="Could not load terms" error={termsQuery.error} />
      ) : null}

      {effectiveTermId != null && workloadQuery.isPending ? (
        <LoadingSpinner label="Loading unassigned offerings…" />
      ) : null}

      {workloadQuery.isError ? (
        <ErrorState
          title="Could not load unassigned courses"
          error={workloadQuery.error}
        />
      ) : null}

      {workloadQuery.data && summary.all === 0 ? (
        <EmptyState
          title="All offerings assigned"
          description={`Every offering in ${workloadQuery.data.term_name} has Preference 1.`}
          action={
            <Link to="/workload" className="btn">
              View Workload
            </Link>
          }
        />
      ) : null}

      {workloadQuery.data && summary.all > 0 && summary.total === 0 ? (
        <EmptyState
          title="No matching offerings"
          description="Nothing unassigned matches the current Course kind filter. Switch to All, Labs only, or Courses to see remaining gaps."
        />
      ) : null}

      {workloadQuery.data && summary.total > 0 ? (
        <div className="unassigned-page__panel surface">
          <div className="unassigned-page__panel-header">
            <div>
              <p className="unassigned-page__eyebrow">Still need Pref 1</p>
              <h3 className="unassigned-page__panel-title">
                {filteredOfferings.length === summary.total
                  ? `${summary.total} course${summary.total === 1 ? '' : 's'} without Preference 1`
                  : `${filteredOfferings.length} of ${summary.total} courses without Preference 1`}
              </h3>
              <p className="unassigned-page__panel-body">
                {workloadQuery.data.term_name}
                {groupFilter !== GROUP_ALL
                  ? ` · ${offeringGroupLabel(groupFilter)}`
                  : ''}
                {kindFilter !== 'all'
                  ? ` · ${
                      COURSE_KIND_FILTER_OPTIONS.find((o) => o.value === kindFilter)
                        ?.label ?? kindFilter
                    }`
                  : ''}
              </p>
            </div>
          </div>

          <div className="unassigned-page__table-wrap">
            {filteredOfferings.length === 0 ? (
              <p className="unassigned-page__empty-filter">
                No unassigned offerings match this group filter.
              </p>
            ) : (
              <table className="unassigned-page__table">
                <thead>
                  <tr>
                    <th>S. No.</th>
                    <th>Code</th>
                    <SortableTh
                      label="Course Title"
                      column="title"
                      sortKey={sortKey}
                      sortDir={sortDir}
                      onSort={handleSort}
                    />
                    <th>Section</th>
                    <th>Course Type</th>
                    <SortableTh
                      label="Group"
                      column="group"
                      sortKey={sortKey}
                      sortDir={sortDir}
                      onSort={handleSort}
                    />
                    <SortableTh
                      label="Crds"
                      column="credits"
                      sortKey={sortKey}
                      sortDir={sortDir}
                      onSort={handleSort}
                    />
                    <th>No. of Stds</th>
                    <SortableTh
                      label="Batch"
                      column="batch"
                      sortKey={sortKey}
                      sortDir={sortDir}
                      onSort={handleSort}
                    />
                  </tr>
                </thead>
                <tbody>
                  {sortedOfferings.map((item, index) => (
                    <UnassignedRow
                      key={item.offering_id}
                      item={item}
                      serialNo={index + 1}
                    />
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>
      ) : null}
    </section>
  )
}

function UnassignedRow({
  item,
  serialNo,
}: {
  item: WorkloadUnassignedOffering
  serialNo: number
}) {
  return (
    <tr>
      <td className="unassigned-page__num">{serialNo}</td>
      <td className="unassigned-page__code">{item.course_code ?? ''}</td>
      <td className="unassigned-page__course">{item.course_title ?? ''}</td>
      <td>{item.section_code ?? ''}</td>
      <td>{item.course_type ?? ''}</td>
      <td>{offeringGroupLabel(item.offering_group)}</td>
      <td className="unassigned-page__num">{formatCredits(item.credit_hours)}</td>
      <td className="unassigned-page__num">
        {item.students != null ? String(item.students) : ''}
      </td>
      <td className="unassigned-page__batch">{item.batch_label ?? '—'}</td>
    </tr>
  )
}
