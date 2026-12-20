import { useEffect, useMemo, useState } from 'react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { DataTable, type DataTableColumn } from '@/components/DataTable'
import { DepartmentBadge } from '@/components/DepartmentBadge'
import { ErrorState } from '@/components/ErrorState'
import { InfoPopover } from '@/components/InfoPopover'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { PageHeader } from '@/components/PageHeader'
import { Pagination } from '@/components/Pagination'
import { SearchBar } from '@/components/SearchBar'
import { SelectField } from '@/components/SelectField'
import { useToast } from '@/context/ToastProvider'
import { useDebouncedValue } from '@/hooks/useDebouncedValue'
import {
  useBatchAdvisorsList,
  useCreateBatchAdvisor,
  useDeleteBatchAdvisor,
  useUpdateBatchAdvisor,
} from '@/hooks/useBatchAdvisors'
import { BatchAdvisorFormDialog } from '@/pages/batch-advisors/BatchAdvisorFormDialog'
import { batchAdvisorsApi, getErrorMessage } from '@/services'
import type { BatchAdvisor, BatchAdvisorPayload } from '@/services'
import { compareCatalogCodes } from '@/utils/catalogOrder'
import { downloadBlob } from '@/utils/downloadBlob'
import './BatchAdvisorsPage.css'

const PAGE_SIZE = 50
const ALL = 'all'
const YEAR_START = 2019
const YEAR_END = 2026

const PROGRAM_OPTIONS = [
  { value: ALL, label: 'All' },
  { value: 'CS', label: 'CS' },
  { value: 'SE', label: 'SE' },
  { value: 'AI', label: 'AI' },
]

export function BatchAdvisorsPage() {
  const { pushToast } = useToast()
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search.trim(), 300)
  const [page, setPage] = useState(1)
  const [programFilter, setProgramFilter] = useState(ALL)
  const [yearFilter, setYearFilter] = useState(ALL)

  const [formOpen, setFormOpen] = useState(false)
  const [formMode, setFormMode] = useState<'create' | 'edit'>('create')
  const [editing, setEditing] = useState<BatchAdvisor | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<BatchAdvisor | null>(null)
  const [exporting, setExporting] = useState(false)

  useEffect(() => {
    setPage(1)
  }, [debouncedSearch, programFilter, yearFilter])

  const yearOptions = useMemo(() => {
    const years = []
    for (let year = YEAR_END; year >= YEAR_START; year -= 1) {
      years.push({ value: String(year), label: String(year) })
    }
    return [{ value: ALL, label: 'All years' }, ...years]
  }, [])

  const listParams = {
    skip: (page - 1) * PAGE_SIZE,
    limit: PAGE_SIZE,
    q: debouncedSearch || undefined,
    program_code: programFilter === ALL ? undefined : programFilter,
    entry_year: yearFilter === ALL ? undefined : Number(yearFilter),
  }

  const listQuery = useBatchAdvisorsList(listParams)
  const createMutation = useCreateBatchAdvisor()
  const updateMutation = useUpdateBatchAdvisor()
  const deleteMutation = useDeleteBatchAdvisor()

  const items = useMemo(() => {
    const rows = listQuery.data?.items ?? []
    return [...rows].sort((a, b) => {
      if (a.entry_year !== b.entry_year) {
        return b.entry_year - a.entry_year
      }
      const programCmp = compareCatalogCodes(a.program_code, b.program_code)
      if (programCmp !== 0) {
        return programCmp
      }
      return a.id - b.id
    })
  }, [listQuery.data?.items])
  const total = listQuery.data?.total ?? 0
  const isInitialLoading = listQuery.isPending && !listQuery.data

  const columns = useMemo<DataTableColumn<BatchAdvisor>[]>(
    () => [
      {
        id: 'faculty',
        header: 'Faculty',
        cell: (row) => (
          <>
            <div>{row.faculty_name}</div>
            <div className="data-table__muted">{row.faculty_full_name}</div>
          </>
        ),
      },
      {
        id: 'designation',
        header: 'Designation',
        cell: (row) => row.designation ?? '—',
      },
      {
        id: 'department',
        header: 'Department',
        cell: (row) =>
          row.department_code ? (
            <DepartmentBadge
              code={row.department_code}
              name={row.department_name}
              showName
            />
          ) : (
            '—'
          ),
      },
      {
        id: 'batch',
        header: 'Batch',
        cell: (row) => (
          <>
            <div>{row.batch_label}</div>
            <div className="data-table__muted">
              {row.program_code} · {row.entry_year}
            </div>
          </>
        ),
      },
      {
        id: 'actions',
        header: 'Actions',
        headerClassName: 'data-table__actions',
        className: 'data-table__actions',
        cell: (row) => (
          <>
            <button type="button" className="btn" onClick={() => openEdit(row)}>
              Edit
            </button>
            <button
              type="button"
              className="btn btn--danger-ghost"
              onClick={() => setDeleteTarget(row)}
            >
              Remove
            </button>
          </>
        ),
      },
    ],
    [],
  )

  function openCreate() {
    setFormMode('create')
    setEditing(null)
    setFormOpen(true)
  }

  function openEdit(row: BatchAdvisor) {
    setFormMode('edit')
    setEditing(row)
    setFormOpen(true)
  }

  async function handleFormSubmit(payload: BatchAdvisorPayload) {
    try {
      if (formMode === 'create') {
        await createMutation.mutateAsync(payload)
        pushToast({
          tone: 'success',
          title: 'Batch advisor added',
        })
      } else if (editing) {
        await updateMutation.mutateAsync({ id: editing.id, payload })
        pushToast({
          tone: 'success',
          title: 'Batch advisor updated',
        })
      }
      setFormOpen(false)
      setEditing(null)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Save failed',
        description: getErrorMessage(error),
      })
      throw error
    }
  }

  async function handleDeleteConfirm() {
    if (!deleteTarget) {
      return
    }
    try {
      await deleteMutation.mutateAsync(deleteTarget)
      pushToast({
        tone: 'success',
        title: 'Batch advisor removed',
        description: `${deleteTarget.faculty_name} · ${deleteTarget.batch_label}`,
      })
      setDeleteTarget(null)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Remove failed',
        description: getErrorMessage(error),
      })
    }
  }

  async function handleExportExcel() {
    setExporting(true)
    try {
      const blob = await batchAdvisorsApi.downloadExcel({
        q: debouncedSearch || undefined,
        program_code: programFilter === ALL ? undefined : programFilter,
        entry_year: yearFilter === ALL ? undefined : Number(yearFilter),
      })
      const parts = ['batch_advisors']
      if (programFilter !== ALL) {
        parts.push(programFilter)
      }
      if (yearFilter !== ALL) {
        parts.push(yearFilter)
      }
      downloadBlob(blob, `${parts.join('_')}.xlsx`)
      pushToast({
        tone: 'success',
        title: 'Excel exported',
      })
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
    <section className="resource-page">
      <PageHeader
        title="Batch Advisors"
        description="Who advises which intake batch and program (CS, SE, AI)."
        actions={
          <>
            <div className="export-action">
              <button
                type="button"
                className="btn"
                disabled={exporting || listQuery.isError}
                onClick={() => {
                  void handleExportExcel()
                }}
              >
                {exporting ? 'Exporting…' : 'Export Excel'}
              </button>
              <InfoPopover label="About Export Excel" title="Export Excel">
                <ul>
                  <li>
                    Downloads the batch advisors matching the current program,
                    year, and search filters
                  </li>
                  <li>Includes faculty, designation, department, batch, and notes</li>
                </ul>
              </InfoPopover>
            </div>
            <button type="button" className="btn btn--primary" onClick={openCreate}>
              Add batch advisor
            </button>
          </>
        }
      />

      <div className="batch-advisors-page__toolbar surface">
        <SelectField
          label="Program"
          value={programFilter}
          options={PROGRAM_OPTIONS}
          onChange={(event) => setProgramFilter(event.target.value)}
        />
        <SelectField
          label="Year"
          value={yearFilter}
          options={yearOptions}
          onChange={(event) => setYearFilter(event.target.value)}
        />
        <SearchBar
          name="batch-advisor-search"
          placeholder="Search by faculty name"
          value={search}
          onChange={setSearch}
          embedded
          className="batch-advisors-page__search"
        />
      </div>
      <div className="resource-page__panel surface">
        {isInitialLoading ? <LoadingSpinner label="Loading batch advisors…" /> : null}

        {listQuery.isError ? (
          <ErrorState
            title="Unable to load batch advisors"
            error={listQuery.error}
            onRetry={() => {
              void listQuery.refetch()
            }}
          />
        ) : null}

        {!isInitialLoading && !listQuery.isError ? (
          <>
            <DataTable
              columns={columns}
              rows={items}
              getRowKey={(row) => row.id}
              emptyMessage={
                debouncedSearch || programFilter !== ALL || yearFilter !== ALL
                  ? 'No batch advisors match these filters.'
                  : 'No batch advisors yet. Add one to get started.'
              }
            />

            <Pagination
              page={page}
              pageSize={PAGE_SIZE}
              total={total}
              onPageChange={setPage}
              disabled={listQuery.isFetching}
            />
          </>
        ) : null}
      </div>

      <BatchAdvisorFormDialog
        open={formOpen}
        mode={formMode}
        initial={editing}
        busy={createMutation.isPending || updateMutation.isPending}
        onClose={() => {
          setFormOpen(false)
          setEditing(null)
        }}
        onSubmit={handleFormSubmit}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Remove batch advisor?"
        message={
          deleteTarget
            ? `Remove “${deleteTarget.faculty_name}” as advisor for ${deleteTarget.batch_label}?`
            : ''
        }
        confirmLabel="Remove"
        danger
        busy={deleteMutation.isPending}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => {
          void handleDeleteConfirm()
        }}
      />
    </section>
  )
}
