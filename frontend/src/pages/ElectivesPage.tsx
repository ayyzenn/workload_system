import { useMemo, useState } from 'react'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { InfoPopover } from '@/components/InfoPopover'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { PageHeader } from '@/components/PageHeader'
import { SelectField } from '@/components/SelectField'
import { useToast } from '@/context/ToastProvider'
import { useElectiveHistoryList } from '@/hooks/useElectives'
import { electivesApi, getErrorMessage } from '@/services'
import type { ElectiveOfferingHistory } from '@/services'
import { compareCatalogCodes, normalizeCatalogCode } from '@/utils/catalogOrder'
import { downloadBlob } from '@/utils/downloadBlob'
import './ElectivesPage.css'

const ALL = 'all'
const YEAR_START = 2019
const YEAR_END = 2026

const PROGRAM_OPTIONS = [
  { value: ALL, label: 'All' },
  { value: 'CS', label: 'CS' },
  { value: 'SE', label: 'SE' },
  { value: 'AI', label: 'AI' },
]

type ProgramGroup = {
  programCode: string
  yearGroups: {
    key: string
    label: string
    year: number
    items: ElectiveOfferingHistory[]
  }[]
}

function formatCredits(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) {
    return '—'
  }
  return Number.isInteger(value) ? String(value) : String(value)
}

function formatSemester(row: ElectiveOfferingHistory): string {
  const season = String(row.season || '').trim().toLowerCase()
  const label =
    season === 'fall'
      ? 'Fall'
      : season === 'spring'
        ? 'Spring'
        : season === 'summer'
          ? 'Summer'
          : season
            ? season.charAt(0).toUpperCase() + season.slice(1)
            : '—'
  const year = row.offering_year
  if (!year) {
    return label
  }
  return `${label} ${year}`
}

function groupElectives(items: ElectiveOfferingHistory[]): ProgramGroup[] {
  const byProgram = new Map<string, ElectiveOfferingHistory[]>()
  for (const item of items) {
    const code = normalizeCatalogCode(item.program_code) || item.program_code
    const list = byProgram.get(code) ?? []
    list.push(item)
    byProgram.set(code, list)
  }

  const programCodes = Array.from(byProgram.keys()).sort(compareCatalogCodes)

  return programCodes.map((programCode) => {
    const programItems = byProgram.get(programCode) ?? []
    const byYear = new Map<number, ElectiveOfferingHistory[]>()
    for (const item of programItems) {
      const list = byYear.get(item.year) ?? []
      list.push(item)
      byYear.set(item.year, list)
    }

    const yearGroups = Array.from(byYear.entries())
      .map(([year, yearItems]) => ({
        key: String(year),
        label: String(year),
        year,
        items: [...yearItems].sort((a, b) => {
          if (a.offering_year !== b.offering_year) {
            return b.offering_year - a.offering_year
          }
          const seasonRank = (s: string) =>
            s === 'fall' ? 0 : s === 'spring' ? 1 : 2
          const seasonCmp =
            seasonRank(String(a.season)) - seasonRank(String(b.season))
          if (seasonCmp !== 0) return seasonCmp
          return a.course_code.localeCompare(b.course_code)
        }),
      }))
      .sort((a, b) => b.year - a.year)

    return { programCode, yearGroups }
  })
}

function groupModifier(programCode: string): string {
  const normalized = normalizeCatalogCode(programCode)
  if (normalized === 'CS' || normalized === 'SE' || normalized === 'AI') {
    return normalized
  }
  if (normalized === 'SH' || normalized === 'EE_CE') {
    return normalized
  }
  return 'default'
}

export function ElectivesPage() {
  const { pushToast } = useToast()
  const [yearFilter, setYearFilter] = useState(ALL)
  const [programFilter, setProgramFilter] = useState(ALL)
  const [exporting, setExporting] = useState(false)

  const listParams = useMemo(() => {
    // API max page size is 200 — higher values return validation_error.
    const params: {
      limit: number
      year?: number
      program_code?: string
    } = { limit: 200 }
    if (yearFilter !== ALL) {
      params.year = Number(yearFilter)
    }
    if (programFilter !== ALL) {
      params.program_code = programFilter
    }
    return params
  }, [yearFilter, programFilter])

  const historyQuery = useElectiveHistoryList(listParams)
  const items = historyQuery.data?.items ?? []
  const total = historyQuery.data?.total ?? 0
  const groups = useMemo(() => groupElectives(items), [items])

  const yearOptions = useMemo(
    () => [
      { value: ALL, label: 'All years' },
      ...Array.from({ length: YEAR_END - YEAR_START + 1 }, (_, index) => {
        const year = YEAR_END - index
        return { value: String(year), label: String(year) }
      }),
    ],
    [],
  )

  async function handleExportExcel() {
    setExporting(true)
    try {
      const blob = await electivesApi.downloadExcel({
        year: yearFilter === ALL ? undefined : Number(yearFilter),
        program_code: programFilter === ALL ? undefined : programFilter,
      })
      const parts = ['electives']
      if (programFilter !== ALL) {
        parts.push(programFilter)
      }
      if (yearFilter !== ALL) {
        parts.push(yearFilter)
      }
      downloadBlob(blob, `${parts.join('_')}.xlsx`)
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
    <section className="electives-page">
      <PageHeader
        title="Electives"
        description="Historical elective offerings across CS, SE, and AI"
        actions={
          <div className="export-action">
            <button
              type="button"
              className="btn"
              disabled={exporting || historyQuery.isError}
              onClick={() => {
                void handleExportExcel()
              }}
            >
              {exporting ? 'Exporting…' : 'Export Excel'}
            </button>
            <InfoPopover label="About Export Excel" title="Export Excel">
              <ul>
                <li>
                  Downloads elective history for the selected program and year
                  filters
                </li>
                <li>Same rows you see grouped on this page</li>
              </ul>
            </InfoPopover>
          </div>
        }
      />

      <div className="info-card-grid">
        <article className="info-card surface">
          <p className="info-card__eyebrow">Filter</p>
          <h3 className="info-card__title">Program</h3>
          <p className="info-card__body">CS, SE and AI</p>
          <div className="info-card__action">
            <SelectField
              label="Program"
              value={programFilter}
              options={PROGRAM_OPTIONS}
              onChange={(event) => setProgramFilter(event.target.value)}
            />
          </div>
        </article>

        <article className="info-card surface">
          <p className="info-card__eyebrow">Filter</p>
          <h3 className="info-card__title">Year</h3>
          <p className="info-card__body">
            {YEAR_START}–{YEAR_END}
          </p>
          <div className="info-card__action">
            <SelectField
              label="Year"
              value={yearFilter}
              options={yearOptions}
              onChange={(event) => setYearFilter(event.target.value)}
            />
          </div>
        </article>

        <article className="info-card surface">
          <p className="info-card__eyebrow">Records</p>
          <h3 className="info-card__title">Matched</h3>
          <p className="info-card__body">
            {historyQuery.isPending
              ? 'Loading historical electives…'
              : total === 0
                ? 'No rows found yet'
                : 'Offerings matching the current filters.'}
          </p>
          <div className="info-card__action">
            <p className="info-card__value">
              {historyQuery.isPending ? '—' : total}
            </p>
          </div>
        </article>
      </div>

      {historyQuery.isPending ? (
        <LoadingSpinner label="Loading elective history…" />
      ) : null}

      {historyQuery.isError ? (
        <ErrorState
          title="Couldn't load elective history"
          error={historyQuery.error}
          showCode={false}
          onRetry={() => {
            void historyQuery.refetch()
          }}
        />
      ) : null}

      {!historyQuery.isPending && !historyQuery.isError && total === 0 ? (
        <div className="electives-page__placeholder surface">
          <EmptyState title="No records found" />
          <div className="electives-page__skeleton" aria-hidden="true">
            {['CS', 'SE', 'AI'].map((code) => (
              <section
                key={code}
                className={`electives-page__group electives-page__group--${code} electives-page__group--empty`}
              >
                <header className="electives-page__group-head">
                  <h3>{code}</h3>
                  <span>0 offerings</span>
                </header>
              </section>
            ))}
          </div>
        </div>
      ) : null}

      {!historyQuery.isPending && !historyQuery.isError && total > 0 ? (
        <div className="electives-page__board">
          {groups.map((group) => (
            <section
              key={group.programCode}
              className={`electives-page__group surface electives-page__group--${groupModifier(group.programCode)}`}
            >
              <header className="electives-page__group-head">
                <h3>{group.programCode}</h3>
                <span>
                  {group.yearGroups.reduce((sum, g) => sum + g.items.length, 0)}{' '}
                  offerings
                </span>
              </header>

              {group.yearGroups.map((yearGroup) => (
                <div key={yearGroup.key} className="electives-page__term">
                  <h4 className="electives-page__term-title">{yearGroup.label}</h4>
                  <div className="electives-page__table-wrap">
                    <table className="electives-page__table">
                      <colgroup>
                        <col className="electives-page__col--code" />
                        <col className="electives-page__col--title" />
                        <col className="electives-page__col--credits" />
                        <col className="electives-page__col--semester" />
                      </colgroup>
                      <thead>
                        <tr>
                          <th scope="col">Code</th>
                          <th scope="col">Title</th>
                          <th scope="col" className="electives-page__num">
                            Credits
                          </th>
                          <th scope="col">Semester</th>
                        </tr>
                      </thead>
                      <tbody>
                        {yearGroup.items.map((row) => (
                          <tr key={row.id}>
                            <td className="electives-page__code">{row.course_code}</td>
                            <td>{row.course_title}</td>
                            <td className="electives-page__num">
                              {formatCredits(row.credits)}
                            </td>
                            <td>{formatSemester(row)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              ))}
            </section>
          ))}
        </div>
      ) : null}
    </section>
  )
}
