import { useEffect, useMemo, useState } from 'react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { DataTable, type DataTableColumn } from '@/components/DataTable'
import { ErrorState } from '@/components/ErrorState'
import { InfoPopover } from '@/components/InfoPopover'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { PageHeader } from '@/components/PageHeader'
import { Pagination } from '@/components/Pagination'
import { SearchBar } from '@/components/SearchBar'
import { SelectField } from '@/components/SelectField'
import { useToast } from '@/context/ToastProvider'
import { useDebouncedValue } from '@/hooks/useDebouncedValue'
import { useDepartmentsList } from '@/hooks/useDepartments'
import {
  useCreateTeacher,
  useDeleteTeacher,
  useTeachersList,
  useUpdateTeacher,
} from '@/hooks/useTeachers'
import { TeacherFormDialog } from '@/pages/teachers/TeacherFormDialog'
import { DepartmentBadge } from '@/components/DepartmentBadge'
import { getErrorMessage, teachersApi } from '@/services'
import type { Teacher, TeacherUpdatePayload } from '@/services'
import { sortByCatalogCode } from '@/utils/catalogOrder'
import { downloadBlob } from '@/utils/downloadBlob'
import './TeachersPage.css'

const PAGE_SIZE = 50
const ALL_DEPARTMENTS = ''
/** Preferred Faculty view when departments load. */
const DEFAULT_DEPARTMENT_CODE = 'CS'

export function TeachersPage() {
  const { pushToast } = useToast()
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search.trim(), 300)
  const [page, setPage] = useState(1)
  const [departmentFilter, setDepartmentFilter] = useState<string>(ALL_DEPARTMENTS)
  const [departmentReady, setDepartmentReady] = useState(false)

  const [formOpen, setFormOpen] = useState(false)
  const [formMode, setFormMode] = useState<'create' | 'edit'>('create')
  const [exporting, setExporting] = useState(false)
  const [editing, setEditing] = useState<Teacher | null>(null)

  const [deleteTarget, setDeleteTarget] = useState<Teacher | null>(null)

  const departmentsQuery = useDepartmentsList({ limit: 200 })
  const departments = departmentsQuery.data?.items ?? []

  useEffect(() => {
    if (departmentReady) {
      return
    }
    // Wait until departments settle (success or error), including empty wipe.
    if (departmentsQuery.isPending) {
      return
    }
    if (!departmentsQuery.isError && departments.length > 0) {
      const preferred =
        departments.find((department) => department.code === DEFAULT_DEPARTMENT_CODE) ??
        departments[0]
      if (preferred) {
        setDepartmentFilter(String(preferred.id))
      }
    }
    setDepartmentReady(true)
  }, [
    departments,
    departmentReady,
    departmentsQuery.isPending,
    departmentsQuery.isError,
  ])

  useEffect(() => {
    setPage(1)
  }, [debouncedSearch, departmentFilter])

  const sortedDepartments = useMemo(
    () => sortByCatalogCode(departments, (d) => d.code, (d) => d.name),
    [departments],
  )

  const departmentSelectOptions = useMemo(
    () => [
      { value: ALL_DEPARTMENTS, label: 'All departments' },
      ...sortedDepartments.map((department) => ({
        value: String(department.id),
        label: `${department.code} — ${department.name}`,
      })),
    ],
    [sortedDepartments],
  )

  const listParams = {
    skip: (page - 1) * PAGE_SIZE,
    limit: PAGE_SIZE,
    q: debouncedSearch || undefined,
    department_id: departmentFilter ? Number(departmentFilter) : undefined,
  }

  const listEnabled = departmentReady
  const listQuery = useTeachersList(listParams, { enabled: listEnabled })
  const createMutation = useCreateTeacher()
  const updateMutation = useUpdateTeacher()
  const deleteMutation = useDeleteTeacher()

  const items = listQuery.data?.items ?? []
  const total = listQuery.data?.total ?? 0
  const isInitialLoading =
    departmentsQuery.isPending ||
    (listEnabled && listQuery.isPending && !listQuery.data)

  const columns = useMemo<DataTableColumn<Teacher>[]>(
    () => [
      {
        id: 'name',
        header: 'Name',
        cell: (teacher) => (
          <>
            <div>{teacher.display_name}</div>
            <div className="data-table__muted">{teacher.full_name}</div>
          </>
        ),
      },
      {
        id: 'department',
        header: 'Department',
        cell: (teacher) => (
          <DepartmentBadge
            code={teacher.department_code}
            name={teacher.department_name}
            showName
          />
        ),
      },
      {
        id: 'rank',
        header: 'Rank',
        cell: (teacher) => teacher.rank_name ?? '—',
      },
      {
        id: 'status',
        header: 'Status',
        cell: (teacher) => {
          if (teacher.on_leave) {
            return <span className="status-badge status-badge--leave">On leave</span>
          }
          if (teacher.is_active) {
            return <span className="status-badge status-badge--active">Active</span>
          }
          return <span className="status-badge status-badge--inactive">Inactive</span>
        },
      },
      {
        id: 'max_courses',
        header: 'Max courses',
        cell: (teacher) => teacher.max_courses,
      },
      {
        id: 'actions',
        header: 'Actions',
        headerClassName: 'data-table__actions',
        className: 'data-table__actions',
        cell: (teacher) => (
          <>
            <button type="button" className="btn" onClick={() => openEdit(teacher)}>
              Edit
            </button>
            <button
              type="button"
              className="btn btn--danger-ghost"
              onClick={() => setDeleteTarget(teacher)}
            >
              Delete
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

  function openEdit(teacher: Teacher) {
    setFormMode('edit')
    setEditing(teacher)
    setFormOpen(true)
  }

  async function handleFormSubmit(payload: TeacherUpdatePayload) {
    try {
      if (formMode === 'create') {
        await createMutation.mutateAsync(payload)
        pushToast({
          tone: 'success',
          title: 'Faculty created',
          description: payload.display_name,
        })
      } else if (editing) {
        await updateMutation.mutateAsync({ id: editing.id, payload })
        pushToast({
          tone: 'success',
          title: 'Faculty updated',
          description: payload.display_name,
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
        title: 'Faculty deleted',
        description: deleteTarget.display_name,
      })
      setDeleteTarget(null)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Delete failed',
        description: getErrorMessage(error),
      })
    }
  }

  async function handleExportExcel() {
    setExporting(true)
    try {
      const blob = await teachersApi.downloadExcel({
        q: debouncedSearch || undefined,
        department_id: departmentFilter ? Number(departmentFilter) : undefined,
      })
      const parts = ['faculty']
      const deptCode = sortedDepartments.find(
        (department) => String(department.id) === departmentFilter,
      )?.code
      if (deptCode) {
        parts.push(deptCode)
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

  const selectedDepartmentLabel =
    sortedDepartments.find((department) => String(department.id) === departmentFilter)
      ?.name ?? 'all departments'

  return (
    <section className="resource-page">
      <PageHeader
        title="Faculty"
        description="Browse faculty by department (CS, Sciences & Humanities, Electrical & Computer Engineering)."
        actions={
          <>
            <button type="button" className="btn btn--primary" onClick={openCreate}>
              Add faculty
            </button>
            <div className="export-action">
              <button
                type="button"
                className="btn"
                disabled={exporting || listQuery.isError || !listEnabled}
                onClick={() => {
                  void handleExportExcel()
                }}
              >
                {exporting ? 'Exporting…' : 'Export Excel'}
              </button>
              <InfoPopover label="About Export Excel" title="Export Excel">
                <ul>
                  <li>
                    Downloads faculty for the selected department (CS, S&amp;H, EE)
                    and the current search
                  </li>
                  <li>
                    Choose <strong>All departments</strong> to export everyone
                  </li>
                  <li>Includes name, designation, department, max courses, and status</li>
                </ul>
              </InfoPopover>
            </div>
          </>
        }
      />

      <div className="teachers-page__toolbar surface">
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

      <SearchBar
        name="teacher-search"
        placeholder="Search by name"
        value={search}
        onChange={setSearch}
      />

      <div className="resource-page__panel surface">
        {isInitialLoading ? <LoadingSpinner label="Loading faculty…" /> : null}

        {listQuery.isError ? (
          <ErrorState
            title="Unable to load faculty"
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
              getRowKey={(teacher) => teacher.id}
              emptyMessage={
                debouncedSearch
                  ? `No faculty match your search in ${selectedDepartmentLabel}.`
                  : departmentFilter
                    ? `No faculty in ${selectedDepartmentLabel} yet. Add one to get started.`
                    : 'No faculty yet. Add the first one.'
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

      <TeacherFormDialog
        open={formOpen}
        mode={formMode}
        initial={editing}
        defaultDepartmentId={
          formMode === 'create' && departmentFilter
            ? Number(departmentFilter)
            : null
        }
        busy={createMutation.isPending || updateMutation.isPending}
        onClose={() => {
          setFormOpen(false)
          setEditing(null)
        }}
        onSubmit={handleFormSubmit}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete faculty?"
        message={
          deleteTarget
            ? `Delete “${deleteTarget.display_name}”? This cannot be undone.`
            : ''
        }
        confirmLabel="Delete"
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
