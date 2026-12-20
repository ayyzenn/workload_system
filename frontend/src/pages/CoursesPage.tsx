import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { DataTable, type DataTableColumn } from '@/components/DataTable'
import { ErrorState } from '@/components/ErrorState'
import { FormModal } from '@/components/FormModal'
import { InfoPopover } from '@/components/InfoPopover'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { PageHeader } from '@/components/PageHeader'
import { Pagination } from '@/components/Pagination'
import { SearchBar } from '@/components/SearchBar'
import { useToast } from '@/context/ToastProvider'
import { useDebouncedValue } from '@/hooks/useDebouncedValue'
import {
  useCoursesList,
  useCreateCourse,
  useDeleteAllCourses,
  useDeleteCourse,
  useUpdateCourse,
} from '@/hooks/useCourses'
import { CourseFormDialog } from '@/pages/courses/CourseFormDialog'
import { DepartmentBadge } from '@/components/DepartmentBadge'
import { coursesApi, getErrorMessage, importsApi, type ExcelImportReport } from '@/services'
import type { Course, CourseUpdatePayload } from '@/services'
import { downloadBlob } from '@/utils/downloadBlob'
import './CoursesPage.css'

const PAGE_SIZE = 10

export function CoursesPage() {
  const { pushToast } = useToast()
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search.trim(), 300)
  const [page, setPage] = useState(1)

  const [formOpen, setFormOpen] = useState(false)
  const [formMode, setFormMode] = useState<'create' | 'edit'>('create')
  const [editing, setEditing] = useState<Course | null>(null)

  const [deleteTarget, setDeleteTarget] = useState<Course | null>(null)
  const [deleteAllOpen, setDeleteAllOpen] = useState(false)
  const [adminToken, setAdminToken] = useState('')

  const [importOpen, setImportOpen] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [importFile, setImportFile] = useState<File | null>(null)
  const [importDryRun, setImportDryRun] = useState(false)
  const [isImporting, setIsImporting] = useState(false)
  const [importReport, setImportReport] = useState<ExcelImportReport | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)
  const importFormId = useId()

  useEffect(() => {
    setPage(1)
  }, [debouncedSearch])

  const listParams = {
    skip: (page - 1) * PAGE_SIZE,
    limit: PAGE_SIZE,
    q: debouncedSearch || undefined,
  }

  const listQuery = useCoursesList(listParams)
  const createMutation = useCreateCourse()
  const updateMutation = useUpdateCourse()
  const deleteMutation = useDeleteCourse()
  const deleteAllMutation = useDeleteAllCourses()

  const items = listQuery.data?.items ?? []
  const total = listQuery.data?.total ?? 0
  const isInitialLoading = listQuery.isPending && !listQuery.data

  const alreadyEnteredIssues = useMemo(
    () =>
      (importReport?.issues ?? []).filter(
        (issue) => issue.code === 'course_already_entered',
      ),
    [importReport],
  )

  const columns = useMemo<DataTableColumn<Course>[]>(
    () => [
      {
        id: 'code',
        header: 'Code',
        cell: (course) => <code className="data-table__code">{course.code}</code>,
      },
      {
        id: 'name',
        header: 'Name',
        cell: (course) => course.name,
      },
      {
        id: 'credit_hours',
        header: 'Credit Hours',
        cell: (course) => course.credit_hours,
      },
      {
        id: 'prerequisites',
        header: 'Pre Req.',
        cell: (course) =>
          course.prerequisite_codes && course.prerequisite_codes.length > 0
            ? course.prerequisite_codes.join(', ')
            : '—',
      },
      {
        id: 'semester',
        header: 'Semester',
        cell: (course) => course.semester ?? '—',
      },
      {
        id: 'department',
        header: 'Department',
        cell: (course) => (
          <DepartmentBadge
            code={course.department_code}
            name={course.department_name}
            showName
          />
        ),
      },
      {
        id: 'active',
        header: 'Active',
        cell: (course) => (
          <span
            className={`status-badge${
              course.is_active ? ' status-badge--active' : ' status-badge--inactive'
            }`}
          >
            {course.is_active ? 'Active' : 'Inactive'}
          </span>
        ),
      },
      {
        id: 'actions',
        header: 'Actions',
        headerClassName: 'data-table__actions',
        className: 'data-table__actions',
        cell: (course) => (
          <>
            <button type="button" className="btn" onClick={() => openEdit(course)}>
              Edit
            </button>
            <button
              type="button"
              className="btn btn--danger-ghost"
              onClick={() => setDeleteTarget(course)}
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

  function openEdit(course: Course) {
    setFormMode('edit')
    setEditing(course)
    setFormOpen(true)
  }

  async function handleFormSubmit(payload: CourseUpdatePayload) {
    try {
      if (formMode === 'create') {
        await createMutation.mutateAsync(payload)
        pushToast({
          tone: 'success',
          title: 'Course created',
          description: `${payload.code} — ${payload.name}`,
        })
      } else if (editing) {
        await updateMutation.mutateAsync({ id: editing.id, payload })
        pushToast({
          tone: 'success',
          title: 'Course updated',
          description: `${payload.code} — ${payload.name}`,
        })
      }
      setFormOpen(false)
      setEditing(null)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Course already entered',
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
        title: 'Course deleted',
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

  async function handleDeleteAllConfirm() {
    try {
      const result = await deleteAllMutation.mutateAsync(adminToken)
      setAdminToken('')
      pushToast({
        tone: 'success',
        title: 'All courses deleted',
        description:
          result.deleted_offerings > 0
            ? `Removed ${result.deleted_courses} courses and ${result.deleted_offerings} preference offerings.`
            : `Removed ${result.deleted_courses} courses.`,
      })
      setDeleteAllOpen(false)
      setPage(1)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Delete all failed',
        description: getErrorMessage(error),
      })
    }
  }

  async function handleImportSubmit() {
    if (!importFile) {
      pushToast({
        tone: 'danger',
        title: 'No file selected',
        description: 'Choose a workbook that includes a Courses sheet.',
      })
      return
    }
    setIsImporting(true)
    try {
      const result = await importsApi.importCourses(importFile, importDryRun)
      setImportReport(result)
      const inserted = result.summary.inserted ?? 0
      const skippedExisting = result.summary.skipped_existing ?? 0
      const skippedInvalid = result.summary.skipped_invalid ?? 0
      const alreadyEntered = result.issues.filter(
        (issue) => issue.code === 'course_already_entered',
      )
      const alreadyPreview = alreadyEntered
        .slice(0, 5)
        .map((issue) => issue.message.replace(/^This course is already entered:\s*/i, ''))
        .join('; ')
      pushToast({
        tone: result.success ? 'success' : 'danger',
        title: result.dry_run ? 'Course import dry run' : 'Course import complete',
        description:
          skippedExisting > 0
            ? `Inserted ${inserted}, already entered ${skippedExisting}, invalid ${skippedInvalid}.${
                alreadyPreview ? ` Examples: ${alreadyPreview}` : ''
              }`
            : `Inserted ${inserted}, skipped ${skippedInvalid} invalid.`,
      })
      if (!result.dry_run) {
        await listQuery.refetch()
      }
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Course import failed',
        description: getErrorMessage(error),
      })
    } finally {
      setIsImporting(false)
    }
  }

  async function handleExportExcel() {
    setExporting(true)
    try {
      const blob = await coursesApi.downloadExcel({
        q: debouncedSearch || undefined,
      })
      downloadBlob(blob, 'courses.xlsx')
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
        title="Courses"
        description="Catalog courses persist until deleted or until Settings → Reset all, which wipes the entire database. Import from Excel (Code, Course, Cr. Hrs., Pre Req.) or add manually."
        actions={
          <>
            <button
              type="button"
              className="btn btn--danger-ghost"
              disabled={
                deleteAllMutation.isPending || (!debouncedSearch && total === 0)
              }
              onClick={() => {
                setAdminToken('')
                setDeleteAllOpen(true)
              }}
            >
              Delete all
            </button>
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
                  <li>Downloads catalog courses matching the current search</li>
                  <li>Includes code, title, credits, department, and prerequisites</li>
                </ul>
              </InfoPopover>
            </div>
            <div className="export-action">
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setImportReport(null)
                  setImportFile(null)
                  setImportDryRun(false)
                  setImportOpen(true)
                }}
              >
                Import courses
              </button>
              <InfoPopover label="About Import courses" title="Import courses">
                <ul>
                  <li>
                    Upload an Excel sheet with Code, Course, Cr. Hrs., and Pre
                    Req. columns
                  </li>
                  <li>Existing course codes are skipped or reported</li>
                </ul>
              </InfoPopover>
            </div>
            <button type="button" className="btn btn--primary" onClick={openCreate}>
              Add course
            </button>
          </>
        }
      />

      <SearchBar
        name="course-search"
        placeholder="Search by code or name"
        value={search}
        onChange={setSearch}
      />

      <div className="resource-page__panel surface">
        {isInitialLoading ? <LoadingSpinner label="Loading courses…" /> : null}

        {listQuery.isError ? (
          <ErrorState
            title="Unable to load courses"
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
              getRowKey={(course) => course.id}
              emptyMessage={
                debouncedSearch
                  ? 'No courses match your search.'
                  : 'No courses yet. Import from Excel or add the first one.'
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

      <CourseFormDialog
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

      <FormModal
        open={importOpen}
        title="Import courses from Excel"
        busy={isImporting}
        submitLabel={importDryRun ? 'Validate courses' : 'Import courses'}
        busyLabel="Importing…"
        onClose={() => {
          if (!isImporting) setImportOpen(false)
        }}
        onSubmit={(event) => {
          event.preventDefault()
          void handleImportSubmit()
        }}
        formClassName="form-modal__form course-import-form"
      >
        <p className="course-import-form__hint">
          Upload a <strong>.xlsx</strong> with columns{" "}
          <strong>Code</strong>, <strong>Course</strong>, <strong>Cr. Hrs.</strong>, and
          optional <strong>Pre Req.</strong> (or a legacy FWMS Courses sheet). Existing
          codes are skipped with “already entered”.
        </p>
        <label className="text-field" htmlFor={`${importFormId}-file`}>
          <span className="text-field__label">Workbook (.xlsx)</span>
          <input
            ref={fileInputRef}
            id={`${importFormId}-file`}
            className="text-field__input"
            type="file"
            accept=".xlsx"
            disabled={isImporting}
            onChange={(event) => setImportFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <label className="course-import-form__checkbox">
          <input
            type="checkbox"
            checked={importDryRun}
            disabled={isImporting}
            onChange={(event) => setImportDryRun(event.target.checked)}
          />
          <span>Dry run (validate only)</span>
        </label>
        {importReport ? (
          <div className="course-import-form__report" role="status">
            <p>
              Inserted {importReport.summary.inserted ?? 0}, already entered{' '}
              {importReport.summary.skipped_existing ?? 0}, invalid{' '}
              {importReport.summary.skipped_invalid ?? 0}.
            </p>
            {alreadyEnteredIssues.length > 0 ? (
              <div className="course-import-form__already">
                <p className="course-import-form__already-title">
                  Already in the database ({alreadyEnteredIssues.length}):
                </p>
                <ul className="course-import-form__already-list">
                  {alreadyEnteredIssues.slice(0, 40).map((issue, index) => (
                    <li key={`already-${issue.row ?? index}-${issue.message}`}>
                      {issue.message.replace(
                        /^This course is already entered:\s*/i,
                        '',
                      )}
                      {issue.row != null ? (
                        <span className="course-import-form__already-row">
                          {' '}
                          (row {issue.row})
                        </span>
                      ) : null}
                    </li>
                  ))}
                </ul>
                {alreadyEnteredIssues.length > 40 ? (
                  <p className="course-import-form__already-more">
                    …and {alreadyEnteredIssues.length - 40} more.
                  </p>
                ) : null}
              </div>
            ) : null}
          </div>
        ) : null}
      </FormModal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete course?"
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

      <ConfirmDialog
        open={deleteAllOpen}
        title="Delete all courses?"
        message={
          !debouncedSearch && total > 0
            ? `Permanently delete all ${total} courses in the catalog? Preference offerings and teaching assignments that use these courses will be removed too. Requires the administrator token from FWMS_ADMIN_TOKEN. This cannot be undone.`
            : 'Permanently delete every course in the catalog? Preference offerings and teaching assignments that use these courses will be removed too. Requires the administrator token from FWMS_ADMIN_TOKEN. This cannot be undone.'
        }
        confirmLabel="Delete all"
        danger
        busy={deleteAllMutation.isPending}
        requireAdminToken
        adminToken={adminToken}
        onAdminTokenChange={setAdminToken}
        onCancel={() => {
          if (!deleteAllMutation.isPending) {
            setDeleteAllOpen(false)
            setAdminToken('')
          }
        }}
        onConfirm={() => {
          void handleDeleteAllConfirm()
        }}
      />
    </section>
  )
}
