import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { AssigneeCombobox } from '@/components/AssigneeCombobox'
import { FormModal } from '@/components/FormModal'
import { SelectField } from '@/components/SelectField'
import { TextField } from '@/components/TextField'
import { useBatchesList } from '@/hooks/useCatalog'
import { useTeachersList } from '@/hooks/useTeachers'
import {
  EMPTY_BATCH_ADVISOR_FORM,
  toBatchAdvisorPayload,
  validateBatchAdvisorForm,
  type BatchAdvisorFormErrors,
  type BatchAdvisorFormValues,
} from '@/pages/batch-advisors/batchAdvisorForm'
import type { BatchAdvisor, BatchAdvisorPayload } from '@/services'
import { compareCatalogCodes } from '@/utils/catalogOrder'

const PROGRAM_OPTIONS = [
  { value: 'CS', label: 'CS' },
  { value: 'SE', label: 'SE' },
  { value: 'AI', label: 'AI' },
]

type BatchAdvisorFormDialogProps = {
  open: boolean
  mode: 'create' | 'edit'
  initial?: BatchAdvisor | null
  busy?: boolean
  onClose: () => void
  onSubmit: (payload: BatchAdvisorPayload) => Promise<void>
}

export function BatchAdvisorFormDialog({
  open,
  mode,
  initial,
  busy = false,
  onClose,
  onSubmit,
}: BatchAdvisorFormDialogProps) {
  const [values, setValues] = useState<BatchAdvisorFormValues>(EMPTY_BATCH_ADVISOR_FORM)
  const [errors, setErrors] = useState<BatchAdvisorFormErrors>({})
  const [formError, setFormError] = useState<string | null>(null)

  const teachersQuery = useTeachersList({ limit: 200 }, { enabled: open })
  const batchesQuery = useBatchesList({ limit: 200 })

  useEffect(() => {
    if (!open) {
      return
    }
    setValues(
      initial
        ? {
            faculty_id: String(initial.faculty_id),
            batch_id: initial.batch_id != null ? String(initial.batch_id) : '',
            entry_year: String(initial.entry_year),
            program_code: initial.program_code,
            notes: initial.notes ?? '',
          }
        : { ...EMPTY_BATCH_ADVISOR_FORM },
    )
    setErrors({})
    setFormError(null)
  }, [open, initial])

  const facultyOptions = useMemo(() => {
    const items = teachersQuery.data?.items ?? []
    return [...items]
      .sort((a, b) => a.display_name.localeCompare(b.display_name))
      .map((teacher) => ({
        value: String(teacher.id),
        label: `${teacher.display_name}${
          teacher.rank_name ? ` — ${teacher.rank_name}` : ''
        }`,
        departmentCode: teacher.department_code,
      }))
  }, [teachersQuery.data?.items])

  const batchOptions = useMemo(() => {
    const items = batchesQuery.data?.items ?? []
    return [...items]
      .sort((a, b) => {
        if (a.entry_year !== b.entry_year) {
          return b.entry_year - a.entry_year
        }
        const programCmp = compareCatalogCodes(a.program_code, b.program_code)
        if (programCmp !== 0) {
          return programCmp
        }
        return a.label.localeCompare(b.label)
      })
      .map((batch) => ({
        value: String(batch.id),
        label: batch.label,
      }))
  }, [batchesQuery.data?.items])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextErrors = validateBatchAdvisorForm(values)
    setErrors(nextErrors)
    setFormError(null)
    if (Object.keys(nextErrors).length > 0) {
      return
    }
    try {
      await onSubmit(toBatchAdvisorPayload(values))
    } catch (error) {
      setFormError(
        error instanceof Error ? error.message : 'Unable to save batch advisor',
      )
    }
  }

  const usingBatch = Boolean(values.batch_id)

  return (
    <FormModal
      open={open}
      title={mode === 'create' ? 'Add batch advisor' : 'Edit batch advisor'}
      busy={busy}
      submitLabel={mode === 'create' ? 'Add' : 'Save changes'}
      formClassName="form-modal__form batch-advisor-form"
      formError={formError}
      onClose={onClose}
      onSubmit={handleSubmit}
    >
      <AssigneeCombobox
        id="faculty_id"
        label="Faculty"
        placeholder="Select faculty"
        options={facultyOptions}
        value={values.faculty_id}
        error={errors.faculty_id}
        hint={teachersQuery.isError ? 'Unable to load faculty' : undefined}
        disabled={busy || teachersQuery.isLoading}
        onChange={(next) => {
          setValues((current) => ({ ...current, faculty_id: next }))
          setErrors((current) => ({ ...current, faculty_id: undefined }))
        }}
      />

      <SelectField
        name="batch_id"
        label="Catalog batch (optional)"
        placeholder="Pick a catalog batch, or leave blank"
        options={[{ value: '', label: '— Use year + program —' }, ...batchOptions]}
        value={values.batch_id}
        hint={
          batchesQuery.isError
            ? 'Unable to load batches'
            : 'Selecting a batch fills year and program automatically'
        }
        disabled={busy || batchesQuery.isLoading}
        onChange={(event) => {
          const batchId = event.target.value
          const batch = (batchesQuery.data?.items ?? []).find(
            (item) => String(item.id) === batchId,
          )
          setValues((current) => ({
            ...current,
            batch_id: batchId,
            entry_year: batch ? String(batch.entry_year) : current.entry_year,
            program_code: batch?.program_code
              ? batch.program_code.toUpperCase()
              : current.program_code,
          }))
          setErrors((current) => ({
            ...current,
            batch_id: undefined,
            entry_year: undefined,
            program_code: undefined,
          }))
        }}
      />

      <SelectField
        name="program_code"
        label="Program"
        placeholder="Select program"
        options={PROGRAM_OPTIONS}
        value={values.program_code}
        error={errors.program_code}
        disabled={busy || usingBatch}
        onChange={(event) => {
          setValues((current) => ({
            ...current,
            program_code: event.target.value,
          }))
          setErrors((current) => ({ ...current, program_code: undefined }))
        }}
      />

      <TextField
        name="entry_year"
        label="Entry year"
        type="number"
        inputMode="numeric"
        min={2000}
        max={2100}
        step={1}
        value={values.entry_year}
        error={errors.entry_year}
        disabled={busy || usingBatch}
        onChange={(event) => {
          setValues((current) => ({ ...current, entry_year: event.target.value }))
          setErrors((current) => ({ ...current, entry_year: undefined }))
        }}
      />

      <TextField
        name="notes"
        label="Notes (optional)"
        value={values.notes}
        autoComplete="off"
        maxLength={2000}
        disabled={busy}
        onChange={(event) => {
          setValues((current) => ({ ...current, notes: event.target.value }))
        }}
      />
    </FormModal>
  )
}
