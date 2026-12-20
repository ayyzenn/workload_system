import { useEffect, useState, type FormEvent } from 'react'
import { FormModal } from '@/components/FormModal'
import { SelectField } from '@/components/SelectField'
import { TextField } from '@/components/TextField'
import { useDepartmentsList } from '@/hooks/useDepartments'
import { useRanksList } from '@/hooks/useRanks'
import {
  EMPTY_TEACHER_FORM,
  defaultMaxCoursesForRank,
  toTeacherPayload,
  validateTeacherForm,
  type TeacherFormErrors,
  type TeacherFormValues,
} from '@/pages/teachers/teacherForm'
import type { Teacher, TeacherUpdatePayload } from '@/services'
import { sortByCatalogCode } from '@/utils/catalogOrder'

type TeacherFormDialogProps = {
  open: boolean
  mode: 'create' | 'edit'
  initial?: Teacher | null
  /** Prefill department when creating (e.g. current Faculty filter). */
  defaultDepartmentId?: number | null
  busy?: boolean
  onClose: () => void
  onSubmit: (payload: TeacherUpdatePayload) => Promise<void>
}

export function TeacherFormDialog({
  open,
  mode,
  initial,
  defaultDepartmentId = null,
  busy = false,
  onClose,
  onSubmit,
}: TeacherFormDialogProps) {
  const [values, setValues] = useState<TeacherFormValues>(EMPTY_TEACHER_FORM)
  const [errors, setErrors] = useState<TeacherFormErrors>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [maxCoursesTouched, setMaxCoursesTouched] = useState(false)

  const departmentsQuery = useDepartmentsList({ limit: 200 })
  const ranksQuery = useRanksList()

  useEffect(() => {
    if (!open) {
      return
    }
    setValues(
      initial
        ? {
            department_id: String(initial.department_id),
            rank_id: String(initial.rank_id),
            full_name: initial.full_name,
            display_name: initial.display_name,
            max_courses: String(initial.max_courses ?? 3),
            // Mutually exclusive: On leave wins; otherwise Active (incl. legacy inactive).
            is_active: !initial.on_leave,
            on_leave: Boolean(initial.on_leave),
          }
        : {
            ...EMPTY_TEACHER_FORM,
            department_id:
              defaultDepartmentId != null ? String(defaultDepartmentId) : '',
          },
    )
    setErrors({})
    setFormError(null)
    setMaxCoursesTouched(Boolean(initial))
  }, [open, initial, defaultDepartmentId])

  const departmentOptions = sortByCatalogCode(
    departmentsQuery.data?.items ?? [],
    (department) => department.code,
    (department) => department.name,
  ).map((department) => ({
    value: String(department.id),
    label: `${department.code} — ${department.name}`,
  }))

  const ranks = ranksQuery.data?.items ?? []
  const rankOptions = ranks.map((rank) => ({
    value: String(rank.id),
    label: rank.name,
  }))

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextErrors = validateTeacherForm(values)
    setErrors(nextErrors)
    setFormError(null)
    if (Object.keys(nextErrors).length > 0) {
      return
    }

    try {
      await onSubmit(toTeacherPayload(values))
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Unable to save faculty')
    }
  }

  return (
    <FormModal
      open={open}
      title={mode === 'create' ? 'Add faculty' : 'Edit faculty'}
      busy={busy}
      submitLabel={mode === 'create' ? 'Create' : 'Save changes'}
      formClassName="form-modal__form teacher-form"
      formError={formError}
      onClose={onClose}
      onSubmit={handleSubmit}
    >
      <SelectField
        name="department_id"
        label="Department"
        placeholder="Select a department"
        options={departmentOptions}
        value={values.department_id}
        error={errors.department_id}
        hint={departmentsQuery.isError ? 'Unable to load departments' : undefined}
        disabled={busy || departmentsQuery.isLoading}
        onChange={(event) => {
          setValues((current) => ({ ...current, department_id: event.target.value }))
          setErrors((current) => ({ ...current, department_id: undefined }))
        }}
      />

      <SelectField
        name="rank_id"
        label="Rank"
        placeholder="Select a rank"
        options={rankOptions}
        value={values.rank_id}
        error={errors.rank_id}
        hint={ranksQuery.isError ? 'Unable to load ranks' : undefined}
        disabled={busy || ranksQuery.isLoading}
        onChange={(event) => {
          const rankId = event.target.value
          const rank = ranks.find((item) => String(item.id) === rankId)
          setErrors((current) => ({ ...current, rank_id: undefined }))
          setValues((current) => ({
            ...current,
            rank_id: rankId,
            ...(mode === 'create' && !maxCoursesTouched
              ? { max_courses: String(defaultMaxCoursesForRank(rank?.code)) }
              : {}),
          }))
        }}
      />

      <TextField
        name="full_name"
        label="Full name"
        value={values.full_name}
        error={errors.full_name}
        hint="Legal name as used in records (max 160)"
        autoComplete="off"
        maxLength={160}
        disabled={busy}
        onChange={(event) => {
          setValues((current) => ({ ...current, full_name: event.target.value }))
          setErrors((current) => ({ ...current, full_name: undefined }))
        }}
      />

      <TextField
        name="display_name"
        label="Display name"
        value={values.display_name}
        error={errors.display_name}
        hint="Short name shown across the app (max 160)"
        autoComplete="off"
        maxLength={160}
        disabled={busy}
        onChange={(event) => {
          setValues((current) => ({ ...current, display_name: event.target.value }))
          setErrors((current) => ({ ...current, display_name: undefined }))
        }}
      />

      <TextField
        name="max_courses"
        label="Max courses"
        type="number"
        inputMode="numeric"
        min={1}
        max={20}
        step={1}
        value={values.max_courses}
        error={errors.max_courses}
        hint="Normal teaching load. One course beyond this is marked Visiting; more than that is an error."
        disabled={busy}
        onChange={(event) => {
          setMaxCoursesTouched(true)
          setValues((current) => ({ ...current, max_courses: event.target.value }))
          setErrors((current) => ({ ...current, max_courses: undefined }))
        }}
      />

      <fieldset className="teacher-form__status" disabled={busy}>
        <legend className="teacher-form__status-legend">Status</legend>
        <div className="teacher-form__status-options">
          <label className="teacher-form__checkbox">
            <input
              type="radio"
              name="teacher_status"
              checked={!values.on_leave}
              disabled={busy}
              onChange={() => {
                setValues((current) => ({
                  ...current,
                  is_active: true,
                  on_leave: false,
                }))
              }}
            />
            <span>Active</span>
          </label>

          <label className="teacher-form__checkbox">
            <input
              type="radio"
              name="teacher_status"
              checked={values.on_leave}
              disabled={busy}
              onChange={() => {
                setValues((current) => ({
                  ...current,
                  is_active: false,
                  on_leave: true,
                }))
              }}
            />
            <span>On leave</span>
          </label>
        </div>
      </fieldset>
    </FormModal>
  )
}
