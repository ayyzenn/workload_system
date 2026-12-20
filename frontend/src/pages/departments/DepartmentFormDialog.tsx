import { useEffect, useState, type FormEvent } from 'react'
import { FormModal } from '@/components/FormModal'
import { TextField } from '@/components/TextField'
import {
  EMPTY_DEPARTMENT_FORM,
  toDepartmentPayload,
  validateDepartmentForm,
  type DepartmentFormErrors,
  type DepartmentFormValues,
} from '@/pages/departments/departmentForm'
import type { Department, DepartmentPayload } from '@/services'

type DepartmentFormDialogProps = {
  open: boolean
  mode: 'create' | 'edit'
  initial?: Department | null
  busy?: boolean
  onClose: () => void
  onSubmit: (payload: DepartmentPayload) => Promise<void>
}

export function DepartmentFormDialog({
  open,
  mode,
  initial,
  busy = false,
  onClose,
  onSubmit,
}: DepartmentFormDialogProps) {
  const [values, setValues] = useState<DepartmentFormValues>(EMPTY_DEPARTMENT_FORM)
  const [errors, setErrors] = useState<DepartmentFormErrors>({})
  const [formError, setFormError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) {
      return
    }
    setValues(
      initial
        ? { code: initial.code, name: initial.name }
        : EMPTY_DEPARTMENT_FORM,
    )
    setErrors({})
    setFormError(null)
  }, [open, initial])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextErrors = validateDepartmentForm(values)
    setErrors(nextErrors)
    setFormError(null)
    if (Object.keys(nextErrors).length > 0) {
      return
    }

    try {
      await onSubmit(toDepartmentPayload(values))
    } catch (error) {
      setFormError(
        error instanceof Error ? error.message : 'Unable to save department',
      )
    }
  }

  return (
    <FormModal
      open={open}
      title={mode === 'create' ? 'Add department' : 'Edit department'}
      busy={busy}
      submitLabel={mode === 'create' ? 'Create' : 'Save changes'}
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
        hint="Full department name (max 120)"
        autoComplete="off"
        maxLength={120}
        disabled={busy}
        onChange={(event) => {
          setValues((current) => ({ ...current, name: event.target.value }))
          setErrors((current) => ({ ...current, name: undefined }))
        }}
      />
    </FormModal>
  )
}
