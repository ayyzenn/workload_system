import { useEffect, useMemo, useState } from 'react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { DataTable, type DataTableColumn } from '@/components/DataTable'
import { ErrorState } from '@/components/ErrorState'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { PageHeader } from '@/components/PageHeader'
import { Pagination } from '@/components/Pagination'
import { SearchBar } from '@/components/SearchBar'
import { useToast } from '@/context/ToastProvider'
import { useDebouncedValue } from '@/hooks/useDebouncedValue'
import {
  useCreateDepartment,
  useDeleteDepartment,
  useDepartmentsList,
  useUpdateDepartment,
} from '@/hooks/useDepartments'
import { DepartmentFormDialog } from '@/pages/departments/DepartmentFormDialog'
import { DepartmentBadge } from '@/components/DepartmentBadge'
import { getErrorMessage } from '@/services'
import type { Department, DepartmentPayload } from '@/services'
import './DepartmentsPage.css'

const PAGE_SIZE = 10

export function DepartmentsPage() {
  const { pushToast } = useToast()
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search.trim(), 300)
  const [page, setPage] = useState(1)

  const [formOpen, setFormOpen] = useState(false)
  const [formMode, setFormMode] = useState<'create' | 'edit'>('create')
  const [editing, setEditing] = useState<Department | null>(null)

  const [deleteTarget, setDeleteTarget] = useState<Department | null>(null)

  useEffect(() => {
    setPage(1)
  }, [debouncedSearch])

  const listParams = {
    skip: (page - 1) * PAGE_SIZE,
    limit: PAGE_SIZE,
    q: debouncedSearch || undefined,
  }

  const listQuery = useDepartmentsList(listParams)
  const createMutation = useCreateDepartment()
  const updateMutation = useUpdateDepartment()
  const deleteMutation = useDeleteDepartment()

  const items = listQuery.data?.items ?? []
  const total = listQuery.data?.total ?? 0
  const isInitialLoading = listQuery.isPending && !listQuery.data

  const columns = useMemo<DataTableColumn<Department>[]>(
    () => [
      {
        id: 'code',
        header: 'Code',
        cell: (department) => <DepartmentBadge code={department.code} />,
      },
      {
        id: 'name',
        header: 'Name',
        cell: (department) => department.name,
      },
      {
        id: 'updated',
        header: 'Updated',
        className: 'data-table__muted',
        cell: (department) => formatDate(department.updated_at),
      },
      {
        id: 'actions',
        header: 'Actions',
        headerClassName: 'data-table__actions',
        className: 'data-table__actions',
        cell: (department) => (
          <>
            <button
              type="button"
              className="btn"
              onClick={() => openEdit(department)}
            >
              Edit
            </button>
            <button
              type="button"
              className="btn btn--danger-ghost"
              onClick={() => setDeleteTarget(department)}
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

  function openEdit(department: Department) {
    setFormMode('edit')
    setEditing(department)
    setFormOpen(true)
  }

  async function handleFormSubmit(payload: DepartmentPayload) {
    try {
      if (formMode === 'create') {
        await createMutation.mutateAsync(payload)
        pushToast({
          tone: 'success',
          title: 'Department created',
          description: `${payload.code} — ${payload.name}`,
        })
      } else if (editing) {
        await updateMutation.mutateAsync({ id: editing.id, payload })
        pushToast({
          tone: 'success',
          title: 'Department updated',
          description: `${payload.code} — ${payload.name}`,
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
        title: 'Department deleted',
        description: `${deleteTarget.code} — ${deleteTarget.name}`,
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

  return (
    <section className="resource-page">
      <PageHeader
        title="Departments"
        description="Manage academic departments used across faculty and programs."
        actions={
          <button type="button" className="btn btn--primary" onClick={openCreate}>
            Add department
          </button>
        }
      />

      <SearchBar
        name="department-search"
        placeholder="Search by code or name"
        value={search}
        onChange={setSearch}
      />

      <div className="resource-page__panel surface">
        {isInitialLoading ? <LoadingSpinner label="Loading departments…" /> : null}

        {listQuery.isError ? (
          <ErrorState
            title="Unable to load departments"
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
              getRowKey={(department) => department.id}
              emptyMessage={
                debouncedSearch
                  ? 'No departments match your search.'
                  : 'No departments yet. Add the first one.'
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

      <DepartmentFormDialog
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
        title="Delete department?"
        message={
          deleteTarget
            ? `Delete “${deleteTarget.code} — ${deleteTarget.name}”? This cannot be undone.`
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

function formatDate(value: string): string {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}
