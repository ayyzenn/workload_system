import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { ErrorState } from '@/components/ErrorState'
import { InfoPopover } from '@/components/InfoPopover'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { PageHeader } from '@/components/PageHeader'
import { SelectField } from '@/components/SelectField'
import { useToast } from '@/context/ToastProvider'
import { useWorkingTerm } from '@/context/WorkingTermProvider'
import {
  useDashboardUnassignedCount,
  useDashboardWorkloadSummary,
  useDepartmentCount,
  usePreferenceCount,
  useTeacherCount,
} from '@/hooks/useDashboardMetrics'
import { useTermsList } from '@/hooks/useTerms'
import { getErrorMessage, workloadApi } from '@/services'
import type { Term } from '@/services'
import { downloadBlob } from '@/utils/downloadBlob'
import './HomePage.css'

function formatNumber(value: number | undefined): string {
  if (value === undefined || Number.isNaN(value)) {
    return '—'
  }
  return Number.isInteger(value) ? String(value) : value.toFixed(1)
}

function termLabel(term: Term): string {
  const season = term.season.charAt(0).toUpperCase() + term.season.slice(1)
  const composed = `${season} ${term.year}`
  if (term.name.trim().toLowerCase() === composed.toLowerCase()) {
    return term.name
  }
  return `${term.name} · ${composed}`
}

function triggerBlobDownload(blob: Blob, filename: string) {
  downloadBlob(blob, filename)
}

type StatCardProps = {
  label: string
  value: string
  hint?: string
  tone?: 'default' | 'accent' | 'warning'
  isLoading?: boolean
  isError?: boolean
}

function StatCard({
  label,
  value,
  hint,
  tone = 'default',
  isLoading,
  isError,
}: StatCardProps) {
  return (
    <article
      className={`stat-card surface surface--compact${
        tone !== 'default' ? ` stat-card--${tone}` : ''
      }`}
    >
      <p className="stat-card__label">{label}</p>
      <p className="stat-card__value">
        {isError ? '—' : isLoading ? <span className="stat-card__skeleton" /> : value}
      </p>
      {hint ? <p className="stat-card__hint">{hint}</p> : null}
    </article>
  )
}

export function HomePage() {
  const { pushToast } = useToast()
  const { resolveDefaultTermId, setWorkingTermId } = useWorkingTerm()

  const termsQuery = useTermsList()
  const terms = useMemo(() => termsQuery.data?.items ?? [], [termsQuery.data])
  const [exporting, setExporting] = useState<'excel' | 'pdf' | null>(null)

  const termId = resolveDefaultTermId(terms)

  const selectedTerm = useMemo(
    () => terms.find((term) => term.id === termId) ?? null,
    [terms, termId],
  )

  const teacherCount = useTeacherCount()
  const departmentCount = useDepartmentCount()
  const preferenceCount = usePreferenceCount(termId)
  const workloadSummary = useDashboardWorkloadSummary(termId)
  const unassignedCount = useDashboardUnassignedCount(termId)

  const summaryTotals = useMemo(() => {
    const items = workloadSummary.data?.items ?? []
    return items.reduce(
      (acc, item) => ({
        offerings: acc.offerings + item.offering_count,
        creditHours: acc.creditHours + Number(item.total_credit_hours),
      }),
      { offerings: 0, creditHours: 0 },
    )
  }, [workloadSummary.data])

  async function handleExport(kind: 'excel' | 'pdf') {
    if (!termId || !selectedTerm) {
      return
    }
    setExporting(kind)
    try {
      const blob =
        kind === 'excel'
          ? await workloadApi.exportExcel(termId)
          : await workloadApi.exportPdf(termId)
      const extension = kind === 'excel' ? 'xlsx' : 'pdf'
      triggerBlobDownload(blob, `workload_${selectedTerm.name}.${extension}`)
      pushToast({
        tone: 'success',
        title: 'Export ready',
        description: `Downloaded ${kind === 'excel' ? 'Excel' : 'PDF'} workload for ${selectedTerm.name}.`,
      })
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Export failed',
        description: getErrorMessage(error),
      })
    } finally {
      setExporting(null)
    }
  }

  return (
    <section className="home-page">
      <PageHeader
        title="Dashboard"
        description="Monitor catalog coverage and term workload at a glance. The academic term here sets the default used across Preferences, Workload, and Unassigned."
        actions={
          <div className="home-page__term-select">
            {termsQuery.isPending ? (
              <LoadingSpinner label="Loading terms…" />
            ) : termsQuery.isError ? (
              <ErrorState
                title="Unable to load terms"
                error={termsQuery.error}
                onRetry={() => {
                  void termsQuery.refetch()
                }}
              />
            ) : (
              <SelectField
                name="dashboard-term"
                label="Academic term"
                value={termId ? String(termId) : ''}
                onChange={(event) => {
                  const next = Number(event.target.value)
                  setWorkingTermId(Number.isInteger(next) && next > 0 ? next : null)
                }}
                options={terms.map((term) => ({
                  value: String(term.id),
                  label: termLabel(term),
                }))}
                placeholder={terms.length === 0 ? 'No terms yet' : 'Select a term'}
                disabled={terms.length === 0}
              />
            )}
          </div>
        }
      />

      <section className="home-page__section" aria-labelledby="catalog-overview-heading">
        <div className="home-page__section-head">
          <h3 id="catalog-overview-heading">Catalog overview</h3>
          <p>Institution-wide totals that persist across terms.</p>
        </div>
        <div className="stat-grid">
          <Link to="/teachers" className="stat-card__link">
            <StatCard
              label="Faculty"
              value={formatNumber(teacherCount.data)}
              isLoading={teacherCount.isPending}
              isError={teacherCount.isError}
            />
          </Link>
          <Link to="/departments" className="stat-card__link">
            <StatCard
              label="Departments"
              value={formatNumber(departmentCount.data)}
              isLoading={departmentCount.isPending}
              isError={departmentCount.isError}
            />
          </Link>
        </div>
      </section>

      <section className="home-page__section" aria-labelledby="term-workload-heading">
        <div className="home-page__section-head">
          <h3 id="term-workload-heading">Term workload</h3>
          <p>
            {selectedTerm
              ? `Figures for ${selectedTerm.name}.`
              : 'Select a term to view assignment progress.'}
          </p>
        </div>
        <div className="stat-grid">
          <StatCard
            label="Courses"
            value={termId ? formatNumber(preferenceCount.data) : '—'}
            hint="Offered this term"
            isLoading={termId != null && preferenceCount.isPending}
            isError={preferenceCount.isError}
          />
          <StatCard
            label="Assigned"
            value={termId ? formatNumber(summaryTotals.offerings) : '—'}
            hint="Pref-1 placements"
            tone="accent"
            isLoading={termId != null && workloadSummary.isPending}
            isError={workloadSummary.isError}
          />
          <StatCard
            label="Credit hours"
            value={termId ? formatNumber(summaryTotals.creditHours) : '—'}
            hint="Assigned load"
            isLoading={termId != null && workloadSummary.isPending}
            isError={workloadSummary.isError}
          />
          <Link to="/unassigned" className="stat-card__link">
            <StatCard
              label="Unassigned"
              value={termId ? formatNumber(unassignedCount.data) : '—'}
              hint="Need Pref 1"
              tone="warning"
              isLoading={termId != null && unassignedCount.isPending}
              isError={unassignedCount.isError}
            />
          </Link>
        </div>
      </section>

      <section className="home-page__export surface" aria-labelledby="export-heading">
        <div className="home-page__export-copy">
          <h3 id="export-heading">Export workload</h3>
          <p>
            {selectedTerm
              ? `Download the generated teaching load for ${selectedTerm.name}.`
              : 'Select a term to enable downloads.'}
          </p>
        </div>
        <div className="home-page__export-actions">
          <div className="export-action">
            <button
              type="button"
              className="btn btn--primary"
              disabled={!termId || exporting !== null}
              onClick={() => {
                void handleExport('excel')
              }}
            >
              {exporting === 'excel' ? 'Exporting…' : 'Export Excel'}
            </button>
            <InfoPopover label="About Export Excel" title="Export Excel">
              <ul>
                <li>Full-term Workload-Final + Overall workbook</li>
                <li>
                  For a department-scoped export, use Workload and set the
                  department filter first
                </li>
              </ul>
            </InfoPopover>
          </div>
          <div className="export-action">
            <button
              type="button"
              className="btn"
              disabled={!termId || exporting !== null}
              onClick={() => {
                void handleExport('pdf')
              }}
            >
              {exporting === 'pdf' ? 'Exporting…' : 'Export PDF'}
            </button>
            <InfoPopover label="About Export PDF" title="Export PDF">
              <ul>
                <li>Printable PDF of the full-term teaching load</li>
              </ul>
            </InfoPopover>
          </div>
        </div>
      </section>
    </section>
  )
}
