import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { FormModal } from '@/components/FormModal'
import { SelectField } from '@/components/SelectField'
import type { Term } from '@/services'

type CopyFromTermDialogProps = {
  open: boolean
  busy?: boolean
  currentTermId: number
  currentTermName: string
  terms: Term[]
  onClose: () => void
  onSubmit: (sourceTermId: number) => void
}

export function CopyFromTermDialog({
  open,
  busy = false,
  currentTermId,
  currentTermName,
  terms,
  onClose,
  onSubmit,
}: CopyFromTermDialogProps) {
  const sourceOptions = useMemo(
    () =>
      terms
        .filter((term) => term.id !== currentTermId)
        .map((term) => ({
          value: String(term.id),
          label: term.name,
        })),
    [terms, currentTermId],
  )

  const [sourceTermId, setSourceTermId] = useState('')
  const [formError, setFormError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) {
      return
    }
    setSourceTermId(sourceOptions[0]?.value ?? '')
    setFormError(null)
  }, [open, sourceOptions])

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const id = Number(sourceTermId)
    if (!Number.isFinite(id) || id <= 0) {
      setFormError('Select a source term')
      return
    }
    if (id === currentTermId) {
      setFormError('Source term must be different from the current term')
      return
    }
    onSubmit(id)
  }

  return (
    <FormModal
      open={open}
      title="Copy from term"
      busy={busy}
      submitLabel="Continue"
      busyLabel="Working…"
      formError={formError}
      size="sm"
      onClose={onClose}
      onSubmit={handleSubmit}
    >
      <p className="form-modal__hint">
        Copy all preference offerings from another term into{' '}
        <strong>{currentTermName}</strong>. The source term is left unchanged.
      </p>
      {sourceOptions.length === 0 ? (
        <p className="form-modal__error" role="alert">
          No other terms are available to copy from.
        </p>
      ) : (
        <SelectField
          name="source_term_id"
          label="Source term"
          value={sourceTermId}
          options={sourceOptions}
          placeholder="Select term"
          disabled={busy}
          onChange={(event) => setSourceTermId(event.target.value)}
        />
      )}
    </FormModal>
  )
}
