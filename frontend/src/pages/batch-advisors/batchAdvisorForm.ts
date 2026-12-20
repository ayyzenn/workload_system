export type BatchAdvisorFormValues = {
  faculty_id: string
  batch_id: string
  entry_year: string
  program_code: string
  notes: string
}

export type BatchAdvisorFormErrors = Partial<
  Record<keyof BatchAdvisorFormValues, string>
>

export const EMPTY_BATCH_ADVISOR_FORM: BatchAdvisorFormValues = {
  faculty_id: '',
  batch_id: '',
  entry_year: '',
  program_code: '',
  notes: '',
}

export function validateBatchAdvisorForm(
  values: BatchAdvisorFormValues,
): BatchAdvisorFormErrors {
  const errors: BatchAdvisorFormErrors = {}
  if (!values.faculty_id) {
    errors.faculty_id = 'Select a faculty member'
  }
  if (values.batch_id) {
    return errors
  }
  if (!values.entry_year.trim()) {
    errors.entry_year = 'Enter an entry year'
  } else {
    const year = Number(values.entry_year)
    if (!Number.isInteger(year) || year < 2000 || year > 2100) {
      errors.entry_year = 'Year must be between 2000 and 2100'
    }
  }
  if (!values.program_code.trim()) {
    errors.program_code = 'Select a program'
  }
  return errors
}

export function toBatchAdvisorPayload(values: BatchAdvisorFormValues) {
  if (values.batch_id) {
    return {
      faculty_id: Number(values.faculty_id),
      batch_id: Number(values.batch_id),
      notes: values.notes.trim() || null,
    }
  }
  return {
    faculty_id: Number(values.faculty_id),
    entry_year: Number(values.entry_year),
    program_code: values.program_code.trim().toUpperCase(),
    notes: values.notes.trim() || null,
  }
}
