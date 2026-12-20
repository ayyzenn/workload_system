import { useEffect, useState, type FormEvent } from 'react'
import { FormModal } from '@/components/FormModal'
import { SelectField } from '@/components/SelectField'
import { TextField } from '@/components/TextField'
import { useDepartmentsList } from '@/hooks/useDepartments'
import {
  EMPTY_COURSE_FORM,
  SEMESTER_OPTIONS,
  toCoursePayload,
  validateCourseForm,
  type CourseFormErrors,
  type CourseFormValues,
} from '@/pages/courses/courseForm'
import type { Course, CourseUpdatePayload } from '@/services'
import { sortByCatalogCode } from '@/utils/catalogOrder'

type CourseFormDialogProps = {
  open: boolean
  mode: 'create' | 'edit'
  initial?: Course | null
  busy?: boolean
  onClose: () => void
  onSubmit: (payload: CourseUpdatePayload) => Promise<void>
}

export function CourseFormDialog({
  open,
  mode,
  initial,
  busy = false,
  onClose,
  onSubmit,
}: CourseFormDialogProps) {
  const [values, setValues] = useState<CourseFormValues>(EMPTY_COURSE_FORM)
  const [errors, setErrors] = useState<CourseFormErrors>({})
  const [formError, setFormError] = useState<string | null>(null)

  const departmentsQuery = useDepartmentsList({ limit: 200 })

  useEffect(() => {
    if (!open) {
      return
    }
    setValues(
      initial
        ? {
            code: initial.code,
            name: initial.name,
            credit_hours: String(initial.credit_hours),
            department_id: initial.department_id ? String(initial.department_id) : '',
            semester: initial.semester ?? '',
            is_active: initial.is_active,
          }
        : EMPTY_COURSE_FORM,
    )
    setErrors({})
    setFormError(null)
  }, [open, initial])

  const departmentOptions = [
    { value: '', label: 'No department' },
    ...sortByCatalogCode(
      departmentsQuery.data?.items ?? [],
      (department) => department.code,
      (department) => department.name,
    ).map((department) => ({
      value: String(department.id),
      label: `${department.code} — ${department.name}`,
    })),
  ]

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextErrors = validateCourseForm(values)
    setErrors(nextErrors)
    setFormError(null)
    if (Object.keys(nextErrors).length > 0) {
      return
    }

    try {
      await onSubmit(toCoursePayload(values))
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Unable to save course')
    }
  }

  return (
    <FormModal
      open={open}
      title={mode === 'create' ? 'Add course' : 'Edit course'}
      busy={busy}
      submitLabel={mode === 'create' ? 'Create' : 'Save changes'}
      formClassName="form-modal__form course-form"
      formError={formError}
      onClose={onClose}
      onSubmit={handleSubmit}
    >
      <TextField
        name="code"
        label="Code"
        value={values.code}
        error={errors.code}
        hint="Short unique code (max 32)"
        autoComplete="off"
        maxLength={32}
        disabled={busy}
        onChange={(event) => {
          setValues((current) => ({ ...current, code: event.target.value }))
          setErrors((current) => ({ ...current, code: undefined }))
        }}
      />

      <TextField
        name="name"
        label="Name"
        value={values.name}
        error={errors.name}
        hint="Full course name (max 200)"
        autoComplete="off"
        maxLength={200}
        disabled={busy}
        onChange={(event) => {
          setValues((current) => ({ ...current, name: event.target.value }))
          setErrors((current) => ({ ...current, name: undefined }))
        }}
      />

      <TextField
        name="credit_hours"
        label="Credit hours"
        type="number"
        min={0.1}
        max={12}
        step={0.1}
        value={values.credit_hours}
        error={errors.credit_hours}
        hint="Greater than 0, up to 12, one decimal place"
        disabled={busy}
        onChange={(event) => {
          setValues((current) => ({ ...current, credit_hours: event.target.value }))
          setErrors((current) => ({ ...current, credit_hours: undefined }))
        }}
      />

      <SelectField
        name="semester"
        label="Semester"
        options={SEMESTER_OPTIONS}
        value={values.semester}
        error={errors.semester}
        disabled={busy}
        onChange={(event) => {
          setValues((current) => ({ ...current, semester: event.target.value }))
          setErrors((current) => ({ ...current, semester: undefined }))
        }}
      />

      <SelectField
        name="department_id"
        label="Department"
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

      <div className="course-form__checkboxes">
        <label className="course-form__checkbox">
          <input
            type="checkbox"
            checked={values.is_active}
            disabled={busy}
            onChange={(event) => {
              setValues((current) => ({ ...current, is_active: event.target.checked }))
            }}
          />
          <span>Active</span>
        </label>
      </div>
    </FormModal>
  )
}
