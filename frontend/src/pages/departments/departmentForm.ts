import type { DepartmentPayload } from '@/services'

export type DepartmentFormValues = {
  code: string
  name: string
}

export type DepartmentFormErrors = Partial<
  Record<keyof DepartmentFormValues, string>
>

export const EMPTY_DEPARTMENT_FORM: DepartmentFormValues = {
  code: '',
  name: '',
}

export function validateDepartmentForm(
  values: DepartmentFormValues,
): DepartmentFormErrors {
  const errors: DepartmentFormErrors = {}
  const code = values.code.trim()
  const name = values.name.trim()

  if (!code) {
    errors.code = 'Code is required'
  } else if (code.length > 32) {
    errors.code = 'Code must be at most 32 characters'
  }

  if (!name) {
    errors.name = 'Name is required'
  } else if (name.length > 120) {
    errors.name = 'Name must be at most 120 characters'
  }

  return errors
}

export function toDepartmentPayload(
  values: DepartmentFormValues,
): DepartmentPayload {
  return {
    code: values.code.trim(),
    name: values.name.trim(),
  }
}
