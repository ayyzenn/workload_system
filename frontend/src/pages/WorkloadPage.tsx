import { memo, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { DepartmentBadge } from '@/components/DepartmentBadge'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { InfoPopover } from '@/components/InfoPopover'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { Modal } from '@/components/Modal'
import { PageHeader } from '@/components/PageHeader'
import { SelectField } from '@/components/SelectField'
import { useToast } from '@/context/ToastProvider'
import { useWorkingTerm } from '@/context/WorkingTermProvider'
import { useDepartmentsList } from '@/hooks/useDepartments'
import {
  useExportWorkloadExcel,
  useWorkloadGenerate,
} from '@/hooks/useWorkload'
import { useTermsList } from '@/hooks/useTerms'
import {
  getErrorMessage,
  type WorkloadPerson,
  type WorkloadSlot,
} from '@/services'
import { sortByCatalogCode } from '@/utils/catalogOrder'
import { compareWorkloadPeopleAllDepartments } from '@/utils/designationOrder'
import { downloadBlob } from '@/utils/downloadBlob'
import './WorkloadPage.css'

/** Sentinel distinct from the empty placeholder option value. */
const ALL_DEPARTMENTS = 'all'
const DEFAULT_DEPARTMENT_CODE = 'CS'

const DEPARTMENT_FILTER_LABELS: Record<string, string> = {
  CS: 'CS',
  SH: 'S&H',
  EE_CE: 'EE',
}

function triggerBlobDownload(blob: Blob, filename: string) {
  downloadBlob(blob, filename)
}

function formatCredits(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) {
    return ''
  }
  return Number.isInteger(value) ? String(value) : String(value)
}

function slotFilled(slot: WorkloadSlot): boolean {
  return Boolean(slot.course_code || slot.course_title || slot.offering_id)
}

function slotLoadBadge(slot: WorkloadSlot): {
  level: 'visiting' | 'error'
  message: string
} | null {
  const level = slot.load_level
  const message = slot.load_message?.trim()
  if (!message) {
    return null
  }
  if (level === 'visiting' || level === 'error') {
    return { level, message }
  }
  if (slot.is_visiting) {
    return { level: 'visiting', message }
  }
  return null
}

function departmentFilterLabel(code: string): string {
  return DEPARTMENT_FILTER_LABELS[code] ?? code
}

export function WorkloadPage() {
  const { pushToast } = useToast()
  const { resolveDefaultTermId } = useWorkingTerm()
  const termsQuery = useTermsList()
  const terms = termsQuery.data?.items ?? []
  const [termId, setTermId] = useState('')
  const [departmentFilter, setDepartmentFilter] = useState(DEFAULT_DEPARTMENT_CODE)
  const [departmentReady, setDepartmentReady] = useState(false)
  const [exportOpen, setExportOpen] = useState(false)
  const [exportDepartmentCode, setExportDepartmentCode] = useState(DEFAULT_DEPARTMENT_CODE)

  const departmentsQuery = useDepartmentsList({ limit: 200 })
  const departments = departmentsQuery.data?.items ?? []

  useEffect(() => {
    if (departmentReady) {
      return
    }
    if (departmentsQuery.isPending) {
      return
    }
    if (!departmentsQuery.isError && departments.length > 0) {
      const preferred =
        departments.find((department) => department.code === DEFAULT_DEPARTMENT_CODE) ??
        departments[0]
      if (preferred) {
        setDepartmentFilter(preferred.code)
      }
    }
    setDepartmentReady(true)
  }, [
    departments,
    departmentReady,
    departmentsQuery.isPending,
    departmentsQuery.isError,
  ])

  const effectiveTermId = useMemo(() => {
    if (termId) {
      return Number(termId)
    }
    return resolveDefaultTermId(terms)
  }, [termId, terms, resolveDefaultTermId])

  const workloadQuery = useWorkloadGenerate(effectiveTermId)
  const exportExcel = useExportWorkloadExcel()

  const sortedDepartments = useMemo(
    () => sortByCatalogCode(departments, (d) => d.code, (d) => d.name),
    [departments],
  )

  const departmentSelectOptions = useMemo(
    () => [
      { value: ALL_DEPARTMENTS, label: 'All' },
      ...sortedDepartments.map((department) => ({
        value: department.code,
        label: departmentFilterLabel(department.code),
      })),
    ],
    [sortedDepartments],
  )

  const filteredPeople = useMemo(() => {
    const people = workloadQuery.data?.people ?? []
    const isAllDepartments = departmentFilter === ALL_DEPARTMENTS
    const scoped = isAllDepartments
      ? people
      : people.filter((person) => person.department_code === departmentFilter)

    // Keep original person object refs so memo(PersonRows) can skip unchanged rows.
    // Single-dept: keep generator order (roster / designation within that dept).
    // All: CS HOD → Directors (CS first) → other HODs → Professors… with CS on top.
    if (!isAllDepartments) {
      return scoped
    }

    return scoped
      .map((person, index) => ({ person, index }))
      .sort((a, b) =>
        compareWorkloadPeopleAllDepartments(a.person, b.person, a.index, b.index),
      )
      .map(({ person }) => person)
  }, [workloadQuery.data?.people, departmentFilter])

  const termOptions = useMemo(
    () =>
      terms.map((term) => ({
        value: String(term.id),
        label: term.name,
      })),
    [terms],
  )

  const selectedTermName =
    workloadQuery.data?.term_name ??
    terms.find((t) => t.id === effectiveTermId)?.name ??
    '—'

  async function handleExport() {
    if (effectiveTermId == null) {
      return
    }
    const dept =
      exportDepartmentCode === ALL_DEPARTMENTS ? null : exportDepartmentCode
    try {
      const blob = await exportExcel.mutateAsync({
        termId: effectiveTermId,
        departmentCode: dept,
      })
      const safeName = selectedTermName.replace(/[^\w\-]+/g, '_').replace(/_+/g, '_')
      const safeDept = dept ? `_${dept.replace(/[^\w\-]+/g, '_')}` : ''
      triggerBlobDownload(blob, `workload_final_${safeName}${safeDept}.xlsx`)
      setExportOpen(false)
      pushToast({
        tone: 'success',
        title: 'Excel export downloaded.',
        description: dept
          ? `Department: ${departmentFilterLabel(dept)}.`
          : 'All departments.',
      })
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Could not export Excel',
        description: getErrorMessage(error),
      })
    }
  }

  return (
    <section className="workload-page">
      <PageHeader
        title="Workload"
        description="Final teaching load by faculty, derived from Preference 1 on the Preferences board."
      />

      <div className="info-card-grid">
        <article className="info-card surface">
          <p className="info-card__eyebrow">Filter</p>
          <h3 className="info-card__title">Term</h3>
          <p className="info-card__body">Choose the academic term to generate.</p>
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

        <article className="info-card surface">
          <p className="info-card__eyebrow">Filter</p>
          <h3 className="info-card__title">Department</h3>
          <p className="info-card__body">Limit the final load table by department.</p>
          <div className="info-card__action">
            <SelectField
              label="Department"
              value={departmentFilter}
              options={departmentSelectOptions}
              placeholder={
                departmentsQuery.isPending ? 'Loading departments…' : 'Select department'
              }
              hint={
                departmentsQuery.isError ? 'Unable to load departments' : undefined
              }
              disabled={departmentsQuery.isPending || departmentsQuery.isError}
              onChange={(event) => setDepartmentFilter(event.target.value)}
            />
          </div>
        </article>

        <article className="info-card surface">
          <p className="info-card__eyebrow">Summary</p>
          <h3 className="info-card__title">Faculty</h3>
          <p className="info-card__body">
            {workloadQuery.data
              ? `Assigned faculty for ${workloadQuery.data.term_name}.`
              : 'Loads after the term workload is built.'}
          </p>
          <p className="info-card__value">
            {workloadQuery.data ? filteredPeople.length : '—'}
          </p>
        </article>

        <article
          className={`info-card surface${
            (workloadQuery.data?.unassigned_offering_count ?? 0) > 0
              ? ' info-card--warning'
              : ''
          }`}
        >
          <p className="info-card__eyebrow">Coverage</p>
          <h3 className="info-card__title">Unassigned</h3>
          <p className="info-card__body">
            Offerings still missing Preference 1.
          </p>
          <p className="info-card__value">
            {workloadQuery.data ? workloadQuery.data.unassigned_offering_count : '—'}
          </p>
          <div className="info-card__action">
            <Link to="/unassigned" className="workload-page__prefs-link">
              View unassigned list
            </Link>
          </div>
        </article>

        <article className="info-card surface">
          <p className="info-card__eyebrow">Export</p>
          <h3 className="info-card__title">Excel</h3>
          <p className="info-card__body">
            Download the final teaching-load sheet for this term.
          </p>
          <div className="info-card__action export-action">
            <button
              type="button"
              className="btn btn--primary"
              disabled={
                effectiveTermId == null ||
                exportExcel.isPending ||
                workloadQuery.isPending ||
                !workloadQuery.data
              }
              onClick={() => {
                setExportDepartmentCode(departmentFilter)
                setExportOpen(true)
              }}
            >
              Export Excel
            </button>
            <InfoPopover label="About Export Excel" title="Export Excel">
              <ul>
                <li>
                  Downloads Workload-Final and Workload-Overall for the selected
                  term
                </li>
                <li>
                  Honors the department filter (CS / S&amp;H / EE) — same faculty
                  you see on this page
                </li>
              </ul>
            </InfoPopover>
          </div>
        </article>
      </div>

      <Modal
        open={exportOpen}
        title="Export Excel"
        size="sm"
        onClose={() => {
          if (!exportExcel.isPending) setExportOpen(false)
        }}
        footer={
          <>
            <button
              type="button"
              className="btn"
              disabled={exportExcel.isPending}
              onClick={() => setExportOpen(false)}
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn--primary"
              disabled={exportExcel.isPending || effectiveTermId == null}
              onClick={() => {
                void handleExport()
              }}
            >
              {exportExcel.isPending ? 'Exporting…' : 'Download Excel'}
            </button>
          </>
        }
      >
        <p className="workload-export__body">
          Choose which faculty department to include in the workbook. Defaults to
          the department filter on this page.
        </p>
        <SelectField
          label="Department"
          value={exportDepartmentCode}
          options={departmentSelectOptions}
          disabled={exportExcel.isPending}
          onChange={(event) => setExportDepartmentCode(event.target.value)}
        />
      </Modal>

      {!termsQuery.isPending && terms.length === 0 ? (
        <EmptyState
          title="No terms yet"
          description="Create a term before generating workload."
        />
      ) : null}

      {termsQuery.isError ? (
        <ErrorState title="Could not load terms" error={termsQuery.error} />
      ) : null}

      {effectiveTermId != null && workloadQuery.isPending ? (
        <LoadingSpinner label="Building workload from preferences…" />
      ) : null}

      {workloadQuery.isError ? (
        <ErrorState title="Could not build workload" error={workloadQuery.error} />
      ) : null}

      {workloadQuery.data ? (
        <div className="workload-final surface">
          <div className="workload-final__table-wrap">
            <table className="workload-final__table">
                <colgroup>
                  <col className="workload-final__col workload-final__col--sno" />
                  <col className="workload-final__col workload-final__col--name" />
                  <col className="workload-final__col workload-final__col--desig" />
                  <col className="workload-final__col workload-final__col--dept" />
                  <col className="workload-final__col workload-final__col--cno" />
                  <col className="workload-final__col workload-final__col--code" />
                  <col className="workload-final__col workload-final__col--title" />
                  <col className="workload-final__col workload-final__col--section" />
                  <col className="workload-final__col workload-final__col--type" />
                  <col className="workload-final__col workload-final__col--cr" />
                  <col className="workload-final__col workload-final__col--stds" />
                  <col className="workload-final__col workload-final__col--status" />
                  <col className="workload-final__col workload-final__col--total" />
                </colgroup>
                <thead>
                  <tr>
                    <th>S. No.</th>
                    <th>Name</th>
                    <th>Designation</th>
                    <th>Dept</th>
                    <th>Course No.</th>
                    <th>Code</th>
                    <th>Course Title</th>
                    <th>Section</th>
                    <th>Course Type</th>
                    <th>Crds</th>
                    <th>No. of Stds</th>
                    <th>Status</th>
                    <th>Total Cr.hrs</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredPeople.length === 0 ? (
                    <tr>
                      <td colSpan={13} className="workload-final__empty">
                        No faculty match the selected department for this term.
                      </td>
                    </tr>
                  ) : (
                    filteredPeople.map((person, index) => (
                      <PersonRows
                        key={person.assignee_id ?? `row-${index}`}
                        person={person}
                        serialNo={index + 1}
                      />
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
      ) : null}
    </section>
  )
}

const PersonRows = memo(function PersonRows({
  person,
  serialNo,
}: {
  person: WorkloadPerson
  serialNo: number
}) {
  const slots = person.slots.length > 0 ? person.slots : [{ course_no: 1 } as WorkloadSlot]

  return (
    <>
      {slots.map((slot, index) => {
        const isFirst = index === 0
        const filled = slotFilled(slot)
        const showIdentity = isFirst
        const showTotal = isFirst
        const loadBadge = filled ? slotLoadBadge(slot) : null

        return (
          <tr
            key={`${person.assignee_id}-${slot.course_no}`}
            className={[
              isFirst ? 'workload-final__row--person-start' : '',
              !filled ? 'workload-final__row--empty-slot' : '',
              loadBadge?.level === 'visiting' ? 'workload-final__row--visiting' : '',
              loadBadge?.level === 'error' ? 'workload-final__row--error' : '',
            ]
              .filter(Boolean)
              .join(' ')}
          >
            <td className="workload-final__sno">
              {showIdentity ? serialNo : ''}
            </td>
            <td className="workload-final__name">
              {showIdentity ? person.name : ''}
            </td>
            <td className="workload-final__desig">
              {showIdentity ? person.designation || '' : ''}
            </td>
            <td className="workload-final__dept">
              {showIdentity ? (
                <DepartmentBadge code={person.department_code} />
              ) : (
                ''
              )}
            </td>
            <td className="workload-final__num">{slot.course_no}</td>
            <td className="workload-final__code">{filled ? slot.course_code ?? '' : ''}</td>
            <td className="workload-final__title">
              {filled ? slot.course_title ?? '' : ''}
            </td>
            <td>{filled ? slot.section_code ?? '' : ''}</td>
            <td>{filled ? slot.course_type ?? '' : ''}</td>
            <td className="workload-final__num">
              {filled ? formatCredits(slot.credit_hours) : ''}
            </td>
            <td className="workload-final__num">
              {filled && slot.students != null ? String(slot.students) : ''}
            </td>
            <td className="workload-final__status-cell">
              {loadBadge ? (
                <span
                  className={`workload-final__status workload-final__status--${loadBadge.level}`}
                >
                  <span className="workload-final__status-arrow" aria-hidden="true">
                    →
                  </span>
                  {loadBadge.message}
                </span>
              ) : null}
            </td>
            <td className="workload-final__num workload-final__total">
              {showTotal ? formatCredits(person.total_credit_hours) : ''}
            </td>
          </tr>
        )
      })}
    </>
  )
})
