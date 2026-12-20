/** Lab vs theory course codes (catalog convention). */

const LAB_CODE_PREFIXES = ['CL', 'SL', 'AL', 'EL', 'ML'] as const

export type CourseKindFilter = 'all' | 'labs' | 'courses'

/** True for lab catalog codes: CL*, SL*, AL*, EL*, ML*. */
export function isLabCourseCode(code: string | null | undefined): boolean {
  if (!code) {
    return false
  }
  const normalized = code.trim().toUpperCase()
  return LAB_CODE_PREFIXES.some((prefix) => normalized.startsWith(prefix))
}

export function matchesCourseKindFilter(
  code: string | null | undefined,
  kind: CourseKindFilter,
): boolean {
  if (kind === 'all') {
    return true
  }
  const isLab = isLabCourseCode(code)
  return kind === 'labs' ? isLab : !isLab
}

export const COURSE_KIND_FILTER_OPTIONS: {
  value: CourseKindFilter
  label: string
}[] = [
  { value: 'all', label: 'All' },
  { value: 'labs', label: 'Labs only' },
  { value: 'courses', label: 'Courses (no labs)' },
]
