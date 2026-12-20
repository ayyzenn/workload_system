import {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
} from 'react'
import { AssigneeCombobox } from '@/components/AssigneeCombobox'
import { FormModal } from '@/components/FormModal'
import { SelectField } from '@/components/SelectField'
import { TextField } from '@/components/TextField'
import { useDebouncedValue } from '@/hooks/useDebouncedValue'
import {
  coursesApi,
  type Batch,
  type Course,
  type PreferenceAssigneeOption,
  type PreferenceBoardRow,
  type PreferenceBoardRowUpdate,
  type PreferencePayload,
  type Section,
} from '@/services'
import { compareCatalogCodes } from '@/utils/catalogOrder'
import {
  INVALID_STUDENT_COUNT_MESSAGE,
  parseExpectedStudents,
} from '@/pages/preferences/studentCount'
import './AddOfferingDialog.css'

const PROGRAM_SECTION_PREFIX: Record<string, string> = {
  CS: 'BCS',
  SE: 'BSE',
  AI: 'BAI',
  MS: 'MS',
  MS_CS: 'MS (CS)',
  MS_DS: 'MS (DS)',
}

const MS_CS_SECTION_HINT = 'MS (CS)'
const MS_DS_SECTION_HINT = 'MS (DS)'
const RESULT_LIMIT = 12

function courseLabel(course: Course): string {
  return `${course.code} — ${course.name}`
}

function courseFromBoardRow(row: PreferenceBoardRow): Course {
  return {
    id: row.course_id,
    code: row.course_code ?? '',
    name: row.course_name ?? '',
    credit_hours: row.credit_hours ?? 0,
    department_id: null,
    semester: null,
    is_active: true,
    created_at: '',
    updated_at: '',
  }
}

export type AddOfferingMode = 'regular' | 'repeat' | 'ms_cs' | 'ms_ds' | 'graduate'

export type EditOfferingSubmit = {
  id: number
  payload: PreferenceBoardRowUpdate
}

type AddOfferingDialogProps = {
  open: boolean
  mode?: AddOfferingMode
  termId: number
  /** When set, dialog edits this existing board row instead of creating. */
  editingRow?: PreferenceBoardRow | null
  /** Required for regular; default selected batch for repeat. */
  batchId?: number | null
  batchLabel?: string
  programCode?: string | null
  /** Required when mode is repeat, or regular opened without a fixed batch. */
  batches?: Batch[]
  noteOptions: string[]
  assigneeOptions: PreferenceAssigneeOption[]
  sections: Section[]
  busy?: boolean
  onClose: () => void
  onSubmit: (payload: PreferencePayload) => Promise<void>
  onUpdate?: (value: EditOfferingSubmit) => Promise<void>
}

export function AddOfferingDialog({
  open,
  mode = 'regular',
  termId,
  editingRow = null,
  batchId = null,
  batchLabel = '',
  programCode = null,
  batches = [],
  noteOptions,
  assigneeOptions,
  sections,
  busy = false,
  onClose,
  onSubmit,
  onUpdate,
}: AddOfferingDialogProps) {
  const isEditing = editingRow != null
  const isRepeat = mode === 'repeat'
  const isMsCs = mode === 'ms_cs' || mode === 'graduate'
  const isMsDs = mode === 'ms_ds'
  const isGraduate = isMsCs || isMsDs
  const msOfferingGroup = isMsDs ? 'ms_ds' : isMsCs ? 'ms_cs' : null
  /** Repeat always; regular when opened without a fixed batch (empty-term CTA). */
  const picksBatch =
    !isEditing && (isRepeat || (!isGraduate && batchId == null))
  const listboxId = useId()
  const inputId = useId()
  const rootRef = useRef<HTMLDivElement>(null)

  const [query, setQuery] = useState('')
  const [courseId, setCourseId] = useState('')
  const [selectedCourse, setSelectedCourse] = useState<Course | null>(null)
  const [listOpen, setListOpen] = useState(false)
  const [highlightIndex, setHighlightIndex] = useState(0)
  const [results, setResults] = useState<Course[]>([])
  const [resultTotal, setResultTotal] = useState(0)
  const [searching, setSearching] = useState(false)
  const [searchError, setSearchError] = useState<string | null>(null)
  const [selectedBatchId, setSelectedBatchId] = useState(
    batchId != null ? String(batchId) : '',
  )
  const [sectionId, setSectionId] = useState('')
  const [note, setNote] = useState('')
  const [students, setStudents] = useState(isGraduate ? '5' : '50')
  const [assigneeId, setAssigneeId] = useState('')
  const [formError, setFormError] = useState<string | null>(null)

  const debouncedQuery = useDebouncedValue(query.trim(), 220)
  const canSearch = debouncedQuery.length >= 1

  const effectiveBatchId = isGraduate
    ? null
    : picksBatch
      ? selectedBatchId
        ? Number(selectedBatchId)
        : null
      : isEditing
        ? selectedBatchId
          ? Number(selectedBatchId)
          : editingRow.batch_id
        : batchId
  const effectiveProgramCode = useMemo(() => {
    if (isGraduate) {
      return 'MS'
    }
    if (picksBatch || (isEditing && isRepeat)) {
      const batch = batches.find((item) => String(item.id) === selectedBatchId)
      return batch?.program_code ?? editingRow?.batch_program_code ?? null
    }
    return programCode ?? editingRow?.batch_program_code ?? null
  }, [
    isGraduate,
    picksBatch,
    isEditing,
    isRepeat,
    programCode,
    batches,
    selectedBatchId,
    editingRow?.batch_program_code,
  ])

  useEffect(() => {
    if (!open) {
      return
    }
    if (editingRow) {
      const course = courseFromBoardRow(editingRow)
      setCourseId(String(editingRow.course_id))
      setSelectedCourse(course)
      setQuery(courseLabel(course))
      setSelectedBatchId(
        editingRow.batch_id != null ? String(editingRow.batch_id) : '',
      )
      setSectionId(String(editingRow.section_id))
      setNote(editingRow.note ?? '')
      setStudents(
        editingRow.expected_students != null
          ? String(editingRow.expected_students)
          : isGraduate
            ? '5'
            : '50',
      )
      setAssigneeId(
        editingRow.pref1_assignee_id != null
          ? String(editingRow.pref1_assignee_id)
          : '',
      )
      setListOpen(false)
      setFormError(null)
      return
    }
    setSelectedBatchId(batchId != null ? String(batchId) : '')
    if (picksBatch && batches.length === 0) {
      setFormError('Create the batch in Catalog first.')
    }
  }, [open, editingRow, batchId, picksBatch, batches.length, isGraduate])

  useEffect(() => {
    if (!open || !listOpen || !canSearch) {
      setResults([])
      setResultTotal(0)
      setSearching(false)
      setSearchError(null)
      return
    }

    let cancelled = false
    setSearching(true)
    setSearchError(null)

    void coursesApi
      .list({
        q: debouncedQuery,
        limit: RESULT_LIMIT,
        is_active: true,
      })
      .then((page) => {
        if (cancelled) {
          return
        }
        setResults(page.items)
        setResultTotal(page.total)
        setHighlightIndex(0)
      })
      .catch(() => {
        if (!cancelled) {
          setResults([])
          setResultTotal(0)
          setSearchError('Could not search courses.')
        }
      })
      .finally(() => {
        if (!cancelled) {
          setSearching(false)
        }
      })

    return () => {
      cancelled = true
    }
  }, [open, listOpen, canSearch, debouncedQuery])

  useEffect(() => {
    if (!listOpen) {
      return
    }

    const onPointerDown = (event: MouseEvent) => {
      const target = event.target as Node | null
      if (target && rootRef.current && !rootRef.current.contains(target)) {
        setListOpen(false)
      }
    }

    document.addEventListener('mousedown', onPointerDown)
    return () => document.removeEventListener('mousedown', onPointerDown)
  }, [listOpen])

  const batchSelectOptions = useMemo(() => {
    // Program order CS → SE → AI → …, then entry year; explicit empty so the
    // browser cannot auto-select the first catalog batch.
    const sorted = [...batches].sort((a, b) => {
      const programDiff = compareCatalogCodes(
        a.program_code ?? '',
        b.program_code ?? '',
      )
      if (programDiff !== 0) {
        return programDiff
      }
      return (a.entry_year ?? 0) - (b.entry_year ?? 0)
    })
    return [
      { value: '', label: 'Select batch…' },
      ...sorted.map((batch) => ({
        value: String(batch.id),
        label: batch.label,
      })),
    ]
  }, [batches])

  const noCatalogBatches = picksBatch && batches.length === 0

  const sectionOptions = useMemo(() => {
    if (isGraduate) {
      const preferred = sections.filter((section) => {
        const code = section.code.toUpperCase()
        const program = section.program_code
        if (isMsDs) {
          return (
            code.includes('MS (DS)') ||
            code.includes('MS DS') ||
            program === 'MS_DS'
          )
        }
        return (
          code.includes('MS (CS)') ||
          code.includes('MS CS') ||
          program === 'MS_CS' ||
          program === 'MS' ||
          code.includes('MS')
        )
      })
      const list = preferred.length > 0 ? preferred : sections
      return list.map((section) => ({
        value: String(section.id),
        label: section.code,
      }))
    }
    const prefix = effectiveProgramCode
      ? PROGRAM_SECTION_PREFIX[effectiveProgramCode]
      : null
    const filtered = sections.filter((section) => {
      if (effectiveProgramCode && section.program_code === effectiveProgramCode) {
        return true
      }
      if (prefix && section.code.toUpperCase().startsWith(prefix.toUpperCase())) {
        return true
      }
      return !effectiveProgramCode
    })
    const list = filtered.length > 0 ? filtered : sections
    return list.map((section) => ({
      value: String(section.id),
      label: section.code,
    }))
  }, [sections, effectiveProgramCode, isGraduate, isMsDs])

  useEffect(() => {
    if (!open || !isGraduate || sectionId) {
      return
    }
    const hint = isMsDs ? MS_DS_SECTION_HINT : MS_CS_SECTION_HINT
    const match = sectionOptions.find((option) =>
      option.label.toUpperCase().includes(hint.toUpperCase()),
    )
    if (match) {
      setSectionId(match.value)
    }
  }, [open, isGraduate, isMsDs, sectionId, sectionOptions])

  const noteSelectOptions = useMemo(
    () => [
      { value: '', label: '—' },
      ...noteOptions.map((value) => ({ value, label: value })),
    ],
    [noteOptions],
  )

  const assigneeSelectOptions = useMemo(
    () => [
      { value: '', label: '— Unassigned —', departmentCode: null as string | null },
      ...assigneeOptions.map((option) => ({
        value: String(option.id),
        label: option.label,
        departmentCode: option.department_code,
      })),
    ],
    [assigneeOptions],
  )

  function resetForm() {
    setQuery('')
    setCourseId('')
    setSelectedCourse(null)
    setListOpen(false)
    setHighlightIndex(0)
    setResults([])
    setResultTotal(0)
    setSelectedBatchId(batchId != null ? String(batchId) : '')
    setSectionId('')
    setNote(isRepeat ? 'Repeat / Lab' : isMsDs ? 'MS DS Core' : isMsCs ? 'MS CS Core' : '')
    setStudents(isGraduate ? '5' : '50')
    setAssigneeId('')
    setFormError(null)
  }

  function selectCourse(course: Course) {
    setCourseId(String(course.id))
    setSelectedCourse(course)
    setQuery(courseLabel(course))
    setListOpen(false)
    setFormError(null)
  }

  function handleQueryChange(value: string) {
    setQuery(value)
    setListOpen(true)
    if (selectedCourse && value !== courseLabel(selectedCourse)) {
      setCourseId('')
      setSelectedCourse(null)
    }
  }

  function handleInputKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Escape') {
      if (listOpen) {
        event.preventDefault()
        event.stopPropagation()
        setListOpen(false)
      }
      return
    }

    if (!listOpen && (event.key === 'ArrowDown' || event.key === 'Enter')) {
      setListOpen(true)
      return
    }

    if (!listOpen || results.length === 0) {
      return
    }

    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setHighlightIndex((index) => (index + 1) % results.length)
      return
    }

    if (event.key === 'ArrowUp') {
      event.preventDefault()
      setHighlightIndex((index) => (index - 1 + results.length) % results.length)
      return
    }

    if (event.key === 'Enter') {
      event.preventDefault()
      const course = results[highlightIndex]
      if (course) {
        selectCourse(course)
      }
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!courseId) {
      setFormError('Search and select a course from the suggestions.')
      return
    }
    if (!isGraduate && effectiveBatchId == null && !(isEditing && isGraduate)) {
      setFormError(
        noCatalogBatches
          ? 'Create the batch in Catalog first.'
          : picksBatch || (isEditing && isRepeat)
            ? 'Choose a batch.'
            : 'Batch is required.',
      )
      return
    }
    if (!sectionId) {
      setFormError('Choose a section.')
      return
    }
    const parsedStudents = parseExpectedStudents(students)
    if (!parsedStudents.ok) {
      setFormError(INVALID_STUDENT_COUNT_MESSAGE)
      return
    }
    const studentCount = parsedStudents.value

    setFormError(null)

    if (isEditing && editingRow && onUpdate) {
      const nextBatchId = isGraduate ? null : effectiveBatchId
      await onUpdate({
        id: editingRow.id,
        payload: {
          course_id: Number(courseId),
          section_id: Number(sectionId),
          expected_students: studentCount ?? undefined,
          clear_expected_students: studentCount === null,
          note: note.trim() || null,
          clear_note: note.trim() === '',
          ...(isGraduate
            ? { clear_batch: true }
            : nextBatchId != null
              ? { batch_id: nextBatchId }
              : {}),
          ...(assigneeId
            ? { pref1_assignee_id: Number(assigneeId) }
            : { clear_pref1: true }),
        },
      })
      resetForm()
      return
    }

    await onSubmit({
      term_id: termId,
      course_id: Number(courseId),
      section_id: Number(sectionId),
      batch_id: effectiveBatchId,
      expected_students: studentCount,
      notes: note.trim() || null,
      assignee_id: assigneeId ? Number(assigneeId) : null,
      offering_group: msOfferingGroup ?? (isRepeat ? 'repeat' : 'regular'),
    })
    resetForm()
  }

  const hint = searchError
    ? searchError
    : searching
      ? 'Searching…'
      : selectedCourse
        ? `Selected ${selectedCourse.code}`
        : query.trim().length === 0
          ? 'Type a course code or name'
          : canSearch && !searching && results.length === 0
            ? 'No matches'
            : resultTotal > results.length
              ? `Showing top ${results.length} of ${resultTotal} matches`
              : results.length > 0
                ? `${results.length} match${results.length === 1 ? '' : 'es'}`
                : 'Type a course code or name'

  const title = isEditing
    ? isMsDs
      ? 'Edit MS (DS) course'
      : isMsCs
        ? 'Edit MS (CS) course'
        : isRepeat
          ? 'Edit repeated course / lab'
          : `Edit course${batchLabel ? ` — ${batchLabel}` : ''}`
    : isMsDs
      ? 'Add MS (DS) course'
      : isMsCs
        ? 'Add MS (CS) course'
        : isRepeat
          ? 'Add repeated course / lab'
          : batchId != null && batchLabel
            ? `Add course — ${batchLabel}`
            : 'Add course'
  const submitLabel = isEditing
    ? 'Save changes'
    : isMsDs
      ? 'Add MS (DS)'
      : isMsCs
        ? 'Add MS (CS)'
        : isRepeat
          ? 'Add repeat'
          : 'Add course'
  const showBatchPicker = picksBatch || (isEditing && isRepeat)

  return (
    <FormModal
      open={open}
      title={title}
      onClose={() => {
        if (!busy) {
          resetForm()
          onClose()
        }
      }}
      onSubmit={handleSubmit}
      busy={busy}
      submitLabel={submitLabel}
      busyLabel={isEditing ? 'Saving…' : 'Adding…'}
      formError={formError}
      size="md"
    >
      {showBatchPicker ? (
        noCatalogBatches ? (
          <p className="add-offering-dialog__catalog-hint" role="status">
            No batches in Catalog yet. Create the batch in Catalog first (e.g.
            Batch 2024 (SE)), then return here to add courses.
          </p>
        ) : (
          <SelectField
            label={isRepeat ? 'For batch' : 'Batch'}
            value={selectedBatchId}
            options={batchSelectOptions}
            required
            hint="All Catalog batches (CS, SE, AI, …). Missing one? Create it in Catalog first."
            onChange={(event) => {
              setSelectedBatchId(event.target.value)
              setSectionId('')
            }}
          />
        )
      ) : null}

      <div ref={rootRef} className="course-combobox">
        <TextField
          id={inputId}
          label="Course"
          value={query}
          placeholder="Search courses… e.g. DevOps or CS4067"
          hint={hint}
          autoComplete="off"
          role="combobox"
          aria-expanded={listOpen}
          aria-controls={listboxId}
          aria-autocomplete="list"
          aria-activedescendant={
            listOpen && results[highlightIndex]
              ? `${listboxId}-opt-${results[highlightIndex].id}`
              : undefined
          }
          onFocus={() => setListOpen(true)}
          onChange={(event) => handleQueryChange(event.target.value)}
          onKeyDown={handleInputKeyDown}
        />

        {listOpen ? (
          <div
            id={listboxId}
            className="course-combobox__menu"
            role="listbox"
            aria-label="Course suggestions"
          >
            {!canSearch ? (
              <p className="course-combobox__empty">
                Start typing to search the catalog.
              </p>
            ) : searching ? (
              <p className="course-combobox__empty">Searching…</p>
            ) : results.length === 0 ? (
              <p className="course-combobox__empty">No courses match “{debouncedQuery}”.</p>
            ) : (
              results.map((course, index) => {
                const active = index === highlightIndex
                const selected = String(course.id) === courseId
                return (
                  <button
                    key={course.id}
                    id={`${listboxId}-opt-${course.id}`}
                    type="button"
                    role="option"
                    aria-selected={selected}
                    className={[
                      'course-combobox__option',
                      active ? 'course-combobox__option--active' : '',
                      selected ? 'course-combobox__option--selected' : '',
                    ]
                      .filter(Boolean)
                      .join(' ')}
                    onMouseEnter={() => setHighlightIndex(index)}
                    onMouseDown={(event) => {
                      event.preventDefault()
                    }}
                    onClick={() => selectCourse(course)}
                  >
                    <span className="course-combobox__code">{course.code}</span>
                    <span className="course-combobox__name">{course.name}</span>
                    <span className="course-combobox__cr">{course.credit_hours} cr</span>
                  </button>
                )
              })
            )}
          </div>
        ) : null}
      </div>

      <SelectField
        label="Section"
        value={sectionId}
        options={sectionOptions}
        placeholder="Select section"
        onChange={(event) => setSectionId(event.target.value)}
      />
      <SelectField
        label="Type"
        value={note}
        options={
          isRepeat && !noteOptions.includes('Repeat / Lab')
            ? [
                { value: '', label: '—' },
                { value: 'Repeat / Lab', label: 'Repeat / Lab' },
                ...noteOptions.map((value) => ({ value, label: value })),
              ]
            : noteSelectOptions
        }
        onChange={(event) => setNote(event.target.value)}
      />
      <TextField
        label="Students"
        type="number"
        min={0}
        value={students}
        onChange={(event) => setStudents(event.target.value)}
      />
      <AssigneeCombobox
        label="Preference 1 (faculty)"
        value={assigneeId}
        options={assigneeSelectOptions}
        disabled={busy}
        onChange={setAssigneeId}
      />
    </FormModal>
  )
}
