import type { CourseUpdatePayload } from '@/services'

export type CourseFormValues = {
  code: string
  name: string
  credit_hours: string
  department_id: string
  semester: string
  is_active: boolean
}

export type CourseFormErrors = Partial<
  Record<'code' | 'name' | 'credit_hours' | 'department_id' | 'semester', string>
>

export const EMPTY_COURSE_FORM: CourseFormValues = {
  code: '',
  name: '',
  credit_hours: '',
  department_id: '',
  semester: '',
  is_active: true,
}

export const SEMESTER_OPTIONS = [
  { value: '', label: 'No semester' },
  { value: 'Spring', label: 'Spring' },
  { value: 'Summer', label: 'Summer' },
  { value: 'Fall', label: 'Fall' },
]

const CREDIT_HOURS_PATTERN = /^\d{1,2}(\.\d)?$/

export function validateCourseForm(values: CourseFormValues): CourseFormErrors {
  const errors: CourseFormErrors = {}
  const code = values.code.trim()
  const name = values.name.trim()
  const creditHours = values.credit_hours.trim()
  const semester = values.semester.trim()

  if (!code) {
    errors.code = 'Code is required'
  } else if (code.length > 32) {
    errors.code = 'Code must be at most 32 characters'
  }

  if (!name) {
    errors.name = 'Name is required'
  } else if (name.length > 200) {
    errors.name = 'Name must be at most 200 characters'
  }

  if (!creditHours) {
    errors.credit_hours = 'Credit hours is required'
  } else if (!CREDIT_HOURS_PATTERN.test(creditHours)) {
    errors.credit_hours = 'Use a number with at most one decimal place'
  } else {
    const numeric = Number(creditHours)
    if (!(numeric > 0) || numeric > 12) {
      errors.credit_hours = 'Credit hours must be greater than 0 and at most 12'
    }
  }

  if (values.department_id && !/^\d+$/.test(values.department_id)) {
    errors.department_id = 'Invalid department'
  }

  if (semester.length > 32) {
    errors.semester = 'Semester must be at most 32 characters'
  }

  return errors
}

export function toCoursePayload(values: CourseFormValues): CourseUpdatePayload {
  const semester = values.semester.trim()
  return {
    code: values.code.trim(),
    name: values.name.trim(),
    credit_hours: values.credit_hours.trim(),
    department_id: values.department_id ? Number(values.department_id) : null,
    semester: semester || null,
    is_active: values.is_active,
  }
}
