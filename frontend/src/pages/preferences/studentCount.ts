/** Parse Preferences student-count input. Empty clears; anything else must be a whole number ≥ 0. */

export type ParsedStudentCount =
  | { ok: true; value: number | null }
  | { ok: false }

const WHOLE_NON_NEGATIVE = /^\d+$/

export function parseExpectedStudents(raw: string): ParsedStudentCount {
  const trimmed = raw.trim()
  if (trimmed === '') {
    return { ok: true, value: null }
  }
  if (!WHOLE_NON_NEGATIVE.test(trimmed)) {
    return { ok: false }
  }
  const value = Number(trimmed)
  if (!Number.isInteger(value) || value < 0) {
    return { ok: false }
  }
  return { ok: true, value }
}

export const INVALID_STUDENT_COUNT_MESSAGE =
  'Students must be a whole number of 0 or more. Leave the field empty to clear it.'
