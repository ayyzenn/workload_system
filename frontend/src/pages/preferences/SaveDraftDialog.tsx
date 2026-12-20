/** Not mounted on PreferencesPage. Backend draft APIs remain live.

Named in-DB snapshots (save/load/export/delete) were built as a UI that was
never wired. Portable JSON import/export on Preferences is the supported
path. Do not delete `POST /preferences/drafts` while this dialog exists.
*/
import { useEffect, useState, type FormEvent } from 'react'
import { FormModal } from '@/components/FormModal'
import { TextField } from '@/components/TextField'

type SaveDraftDialogProps = {
  open: boolean
  busy?: boolean
  onClose: () => void
  onSubmit: (name: string | null) => Promise<void>
}

export function SaveDraftDialog({
  open,
  busy = false,
  onClose,
  onSubmit,
}: SaveDraftDialogProps) {
  const [name, setName] = useState('')
  const [formError, setFormError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) {
      return
    }
    setName('')
    setFormError(null)
  }, [open])

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFormError(null)
    const trimmed = name.trim()
    if (trimmed.length > 120) {
      setFormError('Name must be at most 120 characters')
      return
    }
    try {
      await onSubmit(trimmed || null)
    } catch (error) {
      setFormError(error instanceof Error ? error.message : 'Unable to save draft')
    }
  }

  return (
    <FormModal
      open={open}
      title="Save preference draft"
      busy={busy}
      submitLabel="Save draft"
      busyLabel="Saving…"
      formError={formError}
      size="sm"
      onClose={onClose}
      onSubmit={handleSubmit}
    >
      <TextField
        name="draft_name"
        label="Draft name"
        value={name}
        hint="Leave blank to auto-name as Draft 1, Draft 2, …"
        autoComplete="off"
        maxLength={120}
        disabled={busy}
        onChange={(event) => setName(event.target.value)}
      />
    </FormModal>
  )
}
