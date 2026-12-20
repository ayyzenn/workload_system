/** Course Type / note category helpers (matches backend categorize_course_type). */

export type CourseTypeCategory =
  | 'core'
  | 'elective'
  | 'supporting'
  | 'thesis'
  | 'fyp'
  | 'nc'
  | 'other'

export type CourseTypeCategoryFilter = '' | CourseTypeCategory

export function categorizeCourseType(
  label: string | null | undefined,
): CourseTypeCategory {
  if (!label) {
    return 'other'
  }
  const low = label.toLowerCase().trim()
  // “Elec.” / “Elec” abbreviations used on preference Type labels.
  if (
    low.includes('elect') ||
    low.includes('elec.') ||
    /(^|[^a-z])elec([^a-z]|$)/.test(low)
  ) {
    return 'elective'
  }
  if (low.includes('support')) {
    return 'supporting'
  }
  if (low.includes('thesis')) {
    return 'thesis'
  }
  if (low.includes('fyp') || low.includes('final year')) {
    return 'fyp'
  }
  if (low === 'nc' || low === 'non-credit' || low.includes('non-credit')) {
    return 'nc'
  }
  if (low.includes('core')) {
    return 'core'
  }
  return 'other'
}

export function matchesCourseTypeCategoryFilter(
  note: string | null | undefined,
  filter: CourseTypeCategoryFilter,
): boolean {
  if (!filter) {
    return true
  }
  return categorizeCourseType(note) === filter
}

export function matchesCourseTypeNoteFilter(
  note: string | null | undefined,
  filter: string,
): boolean {
  if (!filter) {
    return true
  }
  return (note ?? '').trim().toLowerCase() === filter.trim().toLowerCase()
}

export const COURSE_TYPE_CATEGORY_FILTER_OPTIONS: {
  value: CourseTypeCategoryFilter
  label: string
}[] = [
  { value: '', label: 'All types' },
  { value: 'core', label: 'Core' },
  { value: 'elective', label: 'Elective' },
  { value: 'supporting', label: 'Supporting' },
  { value: 'thesis', label: 'Thesis' },
  { value: 'fyp', label: 'FYP' },
  { value: 'nc', label: 'Non-credit' },
  { value: 'other', label: 'Other / unset' },
]

/** Compact Core / Elective picker for Preferences Filtering. */
export const PREFERENCES_CATEGORY_FILTER_OPTIONS: {
  value: CourseTypeCategoryFilter
  label: string
}[] = [
  { value: '', label: 'All' },
  { value: 'core', label: 'Core only' },
  { value: 'elective', label: 'Electives only' },
]
