import type { TeacherUpdatePayload } from '@/services'

export type TeacherFormValues = {
  department_id: string
  rank_id: string
  full_name: string
  display_name: string
  max_courses: string
  is_active: boolean
  on_leave: boolean
}

export type TeacherFormErrors = Partial<
  Record<
    'department_id' | 'rank_id' | 'full_name' | 'display_name' | 'max_courses',
    string
  >
>

export const EMPTY_TEACHER_FORM: TeacherFormValues = {
  department_id: '',
  rank_id: '',
  full_name: '',
  display_name: '',
  max_courses: '3',
  is_active: true,
  on_leave: false,
}

/** Rank defaults matching backend teaching_load.default_max_courses_for_rank. */
export function defaultMaxCoursesForRank(rankCode: string | null | undefined): number {
  if (rankCode === 'hod' || rankCode === 'director') {
    return 2
  }
  if (rankCode === 'lab_instructor') {
    return 4
  }
  return 3
}

export function validateTeacherForm(values: TeacherFormValues): TeacherFormErrors {
  const errors: TeacherFormErrors = {}
  const fullName = values.full_name.trim()
  const displayName = values.display_name.trim()
  const maxCoursesRaw = values.max_courses.trim()
  const maxCourses = Number(maxCoursesRaw)

  if (!values.department_id) {
    errors.department_id = 'Department is required'
  }

  if (!values.rank_id) {
    errors.rank_id = 'Rank is required'
  }

  if (!fullName) {
    errors.full_name = 'Full name is required'
  } else if (fullName.length > 160) {
    errors.full_name = 'Full name must be at most 160 characters'
  }

  if (!displayName) {
    errors.display_name = 'Display name is required'
  } else if (displayName.length > 160) {
    errors.display_name = 'Display name must be at most 160 characters'
  }

  if (!maxCoursesRaw) {
    errors.max_courses = 'Max courses is required'
  } else if (!Number.isInteger(maxCourses) || maxCourses < 1 || maxCourses > 20) {
    errors.max_courses = 'Enter a whole number from 1 to 20'
  }

  return errors
}

export function toTeacherPayload(values: TeacherFormValues): TeacherUpdatePayload {
  const onLeave = Boolean(values.on_leave)
  return {
    department_id: Number(values.department_id),
    rank_id: Number(values.rank_id),
    full_name: values.full_name.trim(),
    display_name: values.display_name.trim(),
    max_courses: Number(values.max_courses.trim()),
    // Active ↔ On leave are mutually exclusive; on leave implies not active.
    is_active: !onLeave,
    on_leave: onLeave,
  }
}
