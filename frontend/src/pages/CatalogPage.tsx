import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from 'react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { ErrorState } from '@/components/ErrorState'
import { FormModal } from '@/components/FormModal'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { PageHeader } from '@/components/PageHeader'
import { SelectField } from '@/components/SelectField'
import { TextField } from '@/components/TextField'
import { useToast } from '@/context/ToastProvider'
import {
  useBatchesList,
  useCatalogSections,
  useCourseTypeTagsList,
  useCreateBatch,
  useCreateCourseTypeTag,
  useCreateProgram,
  useCreateSection,
  useCreateTerm,
  useDeleteBatch,
  useDeleteCourseTypeTag,
  useDeleteProgram,
  useDeleteSection,
  useDeleteTerm,
  useProgramsList,
  useUpdateBatch,
  useUpdateCourseTypeTag,
  useUpdateProgram,
  useUpdateSection,
  useUpdateTerm,
} from '@/hooks/useCatalog'
import { useDepartmentsList } from '@/hooks/useDepartments'
import { useTermsList } from '@/hooks/useTerms'
import { DepartmentBadge } from '@/components/DepartmentBadge'
import { getErrorMessage } from '@/services'
import type {
  Batch,
  BatchPayload,
  CourseTypeTag,
  CourseTypeTagPayload,
  Program,
  ProgramPayload,
  Section,
  SectionPayload,
  Term,
  TermPayload,
  TermSeason,
  TermStatus,
} from '@/services'
import { sortByCatalogCode } from '@/utils/catalogOrder'
import './CatalogPage.css'

type CatalogTab = 'terms' | 'programs' | 'batches' | 'sections' | 'notes'

type ProgramLevel = 'undergraduate' | 'graduate'

const UNDERGRAD_PROGRAM_CODES = new Set(['CS', 'SE', 'AI'])

function programLevel(code: string): ProgramLevel {
  const normalized = code.trim().toUpperCase()
  if (UNDERGRAD_PROGRAM_CODES.has(normalized)) {
    return 'undergraduate'
  }
  return 'graduate'
}

const TABS: {
  id: CatalogTab
  label: string
  eyebrow: string
  body: string
}[] = [
  {
    id: 'terms',
    label: 'Terms',
    eyebrow: 'Calendar',
    body: 'Academic terms used by Preferences and Workload.',
  },
  {
    id: 'programs',
    label: 'Programs',
    eyebrow: 'Degrees',
    body: 'Undergraduate (CS, SE, AI) and graduate (MS, PhD) programs.',
  },
  {
    id: 'batches',
    label: 'Batches',
    eyebrow: 'Cohorts',
    body: 'Student intake years that group Preferences offerings.',
  },
  {
    id: 'sections',
    label: 'Sections',
    eyebrow: 'Classes',
    body: 'Section codes available when assigning courses.',
  },
  {
    id: 'notes',
    label: 'Types',
    eyebrow: 'Tags',
    body: 'Course type labels for the Preferences board dropdown.',
  },
]

function formatCount(value: number | null | undefined): string {
  if (value == null || Number.isNaN(value)) {
    return '—'
  }
  return String(value)
}

function termStatusClass(status: TermStatus): string {
  if (status === 'active') {
    return 'catalog-status catalog-status--active'
  }
  if (status === 'archived') {
    return 'catalog-status catalog-status--archived'
  }
  return 'catalog-status catalog-status--draft'
}

export function CatalogPage() {
  const [tab, setTab] = useState<CatalogTab>('terms')
  const activeTab = TABS.find((item) => item.id === tab) ?? TABS[0]

  const termsQuery = useTermsList()
  const programsQuery = useProgramsList({ skip: 0, limit: 200 })
  const batchesQuery = useBatchesList({ limit: 1 })
  const sectionsQuery = useCatalogSections()
  const notesQuery = useCourseTypeTagsList()

  const undergraduateProgramCount = useMemo(() => {
    const items = programsQuery.data?.items ?? []
    return items.filter((program) => programLevel(program.code) === 'undergraduate')
      .length
  }, [programsQuery.data?.items])

  const counts: Record<CatalogTab, number | null> = {
    terms: termsQuery.data?.items.length ?? null,
    programs: programsQuery.isPending ? null : undergraduateProgramCount,
    batches: batchesQuery.data?.total ?? null,
    sections: sectionsQuery.data?.items.length ?? null,
    notes: notesQuery.data?.items.length ?? null,
  }

  return (
    <section className="catalog-page">
      <PageHeader
        title="Catalog"
        description="Reference data for Preferences and Workload — terms, programs, batches, sections, and type tags."
      />

      <div className="catalog-page__section">
        <div className="catalog-page__section-head">
          <h3>Browse</h3>
          <p>Choose what to manage.</p>
        </div>

        <div className="info-card-grid" role="tablist" aria-label="Catalog sections">
          {TABS.map((item) => {
            const active = tab === item.id
            return (
              <button
                key={item.id}
                type="button"
                role="tab"
                aria-selected={active}
                className={`info-card info-card--interactive${
                  active ? ' info-card--active' : ''
                }`}
                onClick={() => setTab(item.id)}
              >
                <p className="info-card__eyebrow">{item.eyebrow}</p>
                <h3 className="info-card__title">{item.label}</h3>
                <p className="info-card__body">{item.body}</p>
                <p className="info-card__value">{formatCount(counts[item.id])}</p>
                <div className="info-card__action">
                  <span className="catalog-hub__cta">
                    {active ? 'Selected' : 'Open'}
                  </span>
                </div>
              </button>
            )
          })}
        </div>
      </div>

      <div className="catalog-page__section">
        <div className="catalog-page__section-head">
          <h3>Records</h3>
          <p>
            Create, edit, or remove {activeTab.label.toLowerCase()}. Changes
            apply wherever Preferences and Workload use this catalog.
          </p>
        </div>

        {tab === 'terms' ? <TermsPanel /> : null}
        {tab === 'programs' ? <ProgramsPanel /> : null}
        {tab === 'batches' ? <BatchesPanel /> : null}
        {tab === 'sections' ? <SectionsPanel /> : null}
        {tab === 'notes' ? <NotesPanel /> : null}
      </div>
    </section>
  )
}

type CatalogPanelProps = {
  title: string
  actionLabel: string
  onAdd: () => void
  loading: boolean
  error: unknown
  empty: boolean
  table: ReactNode
  dialogs: ReactNode
  toolbar?: ReactNode
}

function CatalogPanel({
  title,
  actionLabel,
  onAdd,
  loading,
  error,
  empty,
  table,
  dialogs,
  toolbar,
}: CatalogPanelProps) {
  return (
    <div className="catalog-panel surface">
      <header className="catalog-panel__head">
        <div className="catalog-panel__head-main">
          <h3>{title}</h3>
          {toolbar ? <div className="catalog-panel__toolbar">{toolbar}</div> : null}
        </div>
        <button type="button" className="btn btn--primary" onClick={onAdd}>
          {actionLabel}
        </button>
      </header>
      {loading ? <LoadingSpinner label={`Loading ${title.toLowerCase()}…`} /> : null}
      {error ? (
        <ErrorState title={`Could not load ${title.toLowerCase()}`} error={error} />
      ) : null}
      {!loading && !error && empty ? (
        <p className="catalog-panel__empty">
          Nothing here yet. Use {actionLabel} to create one.
        </p>
      ) : null}
      {!loading && !error && !empty ? (
        <div className="catalog-panel__table-wrap">{table}</div>
      ) : null}
      {dialogs}
    </div>
  )
}

function TermsPanel() {
  const { pushToast } = useToast()
  const listQuery = useTermsList()
  const createMutation = useCreateTerm()
  const updateMutation = useUpdateTerm()
  const deleteMutation = useDeleteTerm()
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Term | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Term | null>(null)

  const items = listQuery.data?.items ?? []
  const busy = createMutation.isPending || updateMutation.isPending

  async function handleSubmit(payload: TermPayload) {
    try {
      if (editing) {
        await updateMutation.mutateAsync({ id: editing.id, payload })
        pushToast({ tone: 'success', title: 'Term updated' })
      } else {
        await createMutation.mutateAsync(payload)
        pushToast({ tone: 'success', title: 'Term created' })
      }
      setFormOpen(false)
      setEditing(null)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Could not save term',
        description: getErrorMessage(error),
      })
      throw error
    }
  }

  return (
    <CatalogPanel
      title="Terms"
      actionLabel="Add term"
      onAdd={() => {
        setEditing(null)
        setFormOpen(true)
      }}
      loading={listQuery.isPending}
      error={listQuery.error}
      empty={!listQuery.isPending && items.length === 0}
      table={
        <table className="catalog-table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Season</th>
              <th>Year</th>
              <th>Status</th>
              <th aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {items.map((term) => (
              <tr key={term.id}>
                <td className="catalog-table__name">{term.name}</td>
                <td className="catalog-table__muted catalog-table__capitalize">
                  {term.season}
                </td>
                <td>{term.year}</td>
                <td>
                  <span className={termStatusClass(term.status)}>{term.status}</span>
                </td>
                <td className="catalog-table__actions">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => {
                      setEditing(term)
                      setFormOpen(true)
                    }}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="btn btn--danger-ghost"
                    onClick={() => setDeleteTarget(term)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      }
      dialogs={
        <>
          <TermFormDialog
            open={formOpen}
            initial={editing}
            busy={busy}
            onClose={() => {
              setFormOpen(false)
              setEditing(null)
            }}
            onSubmit={handleSubmit}
          />
          <ConfirmDialog
            open={deleteTarget != null}
            title="Delete term?"
            message={
              deleteTarget
                ? `Delete “${deleteTarget.name}”? Only empty terms (no offerings) can be removed.`
                : ''
            }
            confirmLabel="Delete"
            busy={deleteMutation.isPending}
            danger
            onCancel={() => setDeleteTarget(null)}
            onConfirm={async () => {
              if (!deleteTarget) return
              try {
                await deleteMutation.mutateAsync(deleteTarget.id)
                pushToast({ tone: 'success', title: 'Term deleted' })
                setDeleteTarget(null)
              } catch (error) {
                pushToast({
                  tone: 'danger',
                  title: 'Could not delete term',
                  description: getErrorMessage(error),
                })
              }
            }}
          />
        </>
      }
    />
  )
}

function ProgramsPanel() {
  const { pushToast } = useToast()
  const listQuery = useProgramsList({ skip: 0, limit: 200 })
  const deptsQuery = useDepartmentsList({ skip: 0, limit: 200 })
  const createMutation = useCreateProgram()
  const updateMutation = useUpdateProgram()
  const deleteMutation = useDeleteProgram()
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Program | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Program | null>(null)
  const [levelFilter, setLevelFilter] = useState<ProgramLevel>('undergraduate')

  const items = sortByCatalogCode(
    listQuery.data?.items ?? [],
    (p) => p.code,
    (p) => p.name,
  )
  const filteredItems = useMemo(
    () => items.filter((program) => programLevel(program.code) === levelFilter),
    [items, levelFilter],
  )
  const undergradCount = useMemo(
    () => items.filter((program) => programLevel(program.code) === 'undergraduate')
      .length,
    [items],
  )
  const graduateCount = useMemo(
    () => items.filter((program) => programLevel(program.code) === 'graduate').length,
    [items],
  )
  const departments = sortByCatalogCode(
    deptsQuery.data?.items ?? [],
    (d) => d.code,
    (d) => d.name,
  )
  const busy = createMutation.isPending || updateMutation.isPending

  async function handleSubmit(payload: ProgramPayload) {
    try {
      if (editing) {
        await updateMutation.mutateAsync({ id: editing.id, payload })
        pushToast({ tone: 'success', title: 'Program updated' })
      } else {
        await createMutation.mutateAsync(payload)
        pushToast({ tone: 'success', title: 'Program created' })
      }
      setFormOpen(false)
      setEditing(null)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Could not save program',
        description: getErrorMessage(error),
      })
      throw error
    }
  }

  return (
    <CatalogPanel
      title="Programs"
      actionLabel="Add program"
      onAdd={() => {
        setEditing(null)
        setFormOpen(true)
      }}
      loading={listQuery.isPending}
      error={listQuery.error}
      empty={!listQuery.isPending && items.length === 0}
      toolbar={
        <div
          className="catalog-level-toggle"
          role="group"
          aria-label="Program level"
        >
          <button
            type="button"
            className={`catalog-level-toggle__btn${
              levelFilter === 'undergraduate'
                ? ' catalog-level-toggle__btn--active'
                : ''
            }`}
            aria-pressed={levelFilter === 'undergraduate'}
            onClick={() => setLevelFilter('undergraduate')}
          >
            Undergrad ({undergradCount})
          </button>
          <button
            type="button"
            className={`catalog-level-toggle__btn${
              levelFilter === 'graduate' ? ' catalog-level-toggle__btn--active' : ''
            }`}
            aria-pressed={levelFilter === 'graduate'}
            onClick={() => setLevelFilter('graduate')}
          >
            Grad ({graduateCount})
          </button>
        </div>
      }
      table={
        filteredItems.length === 0 ? (
          <p className="catalog-panel__empty">
            {levelFilter === 'undergraduate'
              ? 'No undergraduate programs yet. Undergrad codes are CS, SE, and AI.'
              : 'No graduate programs yet. Add MS or PhD program codes here.'}
          </p>
        ) : (
        <table className="catalog-table">
          <thead>
            <tr>
              <th>Code</th>
              <th>Name</th>
              <th>Department</th>
              <th aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {filteredItems.map((program) => (
              <tr key={program.id}>
                <td>
                  <code>{program.code}</code>
                </td>
                <td className="catalog-table__name">{program.name}</td>
                <td>
                  <DepartmentBadge
                    code={program.department_code}
                    name={program.department_name}
                    showName
                  />
                </td>
                <td className="catalog-table__actions">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => {
                      setEditing(program)
                      setFormOpen(true)
                    }}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="btn btn--danger-ghost"
                    onClick={() => setDeleteTarget(program)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        )
      }
      dialogs={
        <>
          <ProgramFormDialog
            open={formOpen}
            initial={editing}
            departments={departments.map((d) => ({
              value: String(d.id),
              label: `${d.code} — ${d.name}`,
            }))}
            busy={busy}
            onClose={() => {
              setFormOpen(false)
              setEditing(null)
            }}
            onSubmit={handleSubmit}
          />
          <ConfirmDialog
            open={deleteTarget != null}
            title="Delete program?"
            message={
              deleteTarget
                ? `Delete “${deleteTarget.code}”? Programs with batches or sections cannot be removed.`
                : ''
            }
            confirmLabel="Delete"
            busy={deleteMutation.isPending}
            danger
            onCancel={() => setDeleteTarget(null)}
            onConfirm={async () => {
              if (!deleteTarget) return
              try {
                await deleteMutation.mutateAsync(deleteTarget.id)
                pushToast({ tone: 'success', title: 'Program deleted' })
                setDeleteTarget(null)
              } catch (error) {
                pushToast({
                  tone: 'danger',
                  title: 'Could not delete program',
                  description: getErrorMessage(error),
                })
              }
            }}
          />
        </>
      }
    />
  )
}

function BatchesPanel() {
  const { pushToast } = useToast()
  const listQuery = useBatchesList({ skip: 0, limit: 200 })
  const programsQuery = useProgramsList({ skip: 0, limit: 200 })
  const createMutation = useCreateBatch()
  const updateMutation = useUpdateBatch()
  const deleteMutation = useDeleteBatch()
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Batch | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Batch | null>(null)

  const items = listQuery.data?.items ?? []
  const programs = sortByCatalogCode(
    programsQuery.data?.items ?? [],
    (p) => p.code,
    (p) => p.name,
  )
  const busy = createMutation.isPending || updateMutation.isPending

  async function handleSubmit(payload: BatchPayload) {
    try {
      if (editing) {
        await updateMutation.mutateAsync({ id: editing.id, payload })
        pushToast({ tone: 'success', title: 'Batch updated' })
      } else {
        await createMutation.mutateAsync(payload)
        pushToast({ tone: 'success', title: 'Batch created' })
      }
      setFormOpen(false)
      setEditing(null)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Could not save batch',
        description: getErrorMessage(error),
      })
      throw error
    }
  }

  return (
    <CatalogPanel
      title="Batches"
      actionLabel="Add batch"
      onAdd={() => {
        setEditing(null)
        setFormOpen(true)
      }}
      loading={listQuery.isPending}
      error={listQuery.error}
      empty={!listQuery.isPending && items.length === 0}
      table={
        <table className="catalog-table">
          <thead>
            <tr>
              <th>Label</th>
              <th>Year</th>
              <th>Program</th>
              <th aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {items.map((batch) => (
              <tr key={batch.id}>
                <td className="catalog-table__name">{batch.label}</td>
                <td>{batch.entry_year}</td>
                <td className="catalog-table__muted">{batch.program_code ?? '—'}</td>
                <td className="catalog-table__actions">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => {
                      setEditing(batch)
                      setFormOpen(true)
                    }}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="btn btn--danger-ghost"
                    onClick={() => setDeleteTarget(batch)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      }
      dialogs={
        <>
          <BatchFormDialog
            open={formOpen}
            initial={editing}
            programs={programs}
            busy={busy}
            onClose={() => {
              setFormOpen(false)
              setEditing(null)
            }}
            onSubmit={handleSubmit}
          />
          <ConfirmDialog
            open={deleteTarget != null}
            title="Delete batch?"
            message={
              deleteTarget
                ? `Delete “${deleteTarget.label}”? Batches with offerings cannot be removed.`
                : ''
            }
            confirmLabel="Delete"
            busy={deleteMutation.isPending}
            danger
            onCancel={() => setDeleteTarget(null)}
            onConfirm={async () => {
              if (!deleteTarget) return
              try {
                await deleteMutation.mutateAsync(deleteTarget.id)
                pushToast({ tone: 'success', title: 'Batch deleted' })
                setDeleteTarget(null)
              } catch (error) {
                pushToast({
                  tone: 'danger',
                  title: 'Could not delete batch',
                  description: getErrorMessage(error),
                })
              }
            }}
          />
        </>
      }
    />
  )
}

function SectionsPanel() {
  const { pushToast } = useToast()
  const listQuery = useCatalogSections()
  const programsQuery = useProgramsList({ skip: 0, limit: 200 })
  const createMutation = useCreateSection()
  const updateMutation = useUpdateSection()
  const deleteMutation = useDeleteSection()
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<Section | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<Section | null>(null)

  const items = listQuery.data?.items ?? []
  const programs = sortByCatalogCode(
    programsQuery.data?.items ?? [],
    (p) => p.code,
    (p) => p.name,
  )
  const busy = createMutation.isPending || updateMutation.isPending

  async function handleSubmit(payload: SectionPayload) {
    try {
      if (editing) {
        await updateMutation.mutateAsync({ id: editing.id, payload })
        pushToast({ tone: 'success', title: 'Section updated' })
      } else {
        await createMutation.mutateAsync(payload)
        pushToast({ tone: 'success', title: 'Section created' })
      }
      setFormOpen(false)
      setEditing(null)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Could not save section',
        description: getErrorMessage(error),
      })
      throw error
    }
  }

  return (
    <CatalogPanel
      title="Sections"
      actionLabel="Add section"
      onAdd={() => {
        setEditing(null)
        setFormOpen(true)
      }}
      loading={listQuery.isPending}
      error={listQuery.error}
      empty={!listQuery.isPending && items.length === 0}
      table={
        <table className="catalog-table">
          <thead>
            <tr>
              <th>Code</th>
              <th>Program</th>
              <th>Semester</th>
              <th>Letter</th>
              <th aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {items.map((section) => (
              <tr key={section.id}>
                <td>
                  <code>{section.code}</code>
                </td>
                <td className="catalog-table__muted">{section.program_code ?? '—'}</td>
                <td>{section.study_year}</td>
                <td>{section.section_letter}</td>
                <td className="catalog-table__actions">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => {
                      setEditing(section)
                      setFormOpen(true)
                    }}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="btn btn--danger-ghost"
                    onClick={() => setDeleteTarget(section)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      }
      dialogs={
        <>
          <SectionFormDialog
            open={formOpen}
            initial={editing}
            programs={programs}
            busy={busy}
            onClose={() => {
              setFormOpen(false)
              setEditing(null)
            }}
            onSubmit={handleSubmit}
          />
          <ConfirmDialog
            open={deleteTarget != null}
            title="Delete section?"
            message={
              deleteTarget
                ? `Delete “${deleteTarget.code}”? Sections with offerings cannot be removed.`
                : ''
            }
            confirmLabel="Delete"
            busy={deleteMutation.isPending}
            danger
            onCancel={() => setDeleteTarget(null)}
            onConfirm={async () => {
              if (!deleteTarget) return
              try {
                await deleteMutation.mutateAsync(deleteTarget.id)
                pushToast({ tone: 'success', title: 'Section deleted' })
                setDeleteTarget(null)
              } catch (error) {
                pushToast({
                  tone: 'danger',
                  title: 'Could not delete section',
                  description: getErrorMessage(error),
                })
              }
            }}
          />
        </>
      }
    />
  )
}

function NotesPanel() {
  const { pushToast } = useToast()
  const listQuery = useCourseTypeTagsList()
  const createMutation = useCreateCourseTypeTag()
  const updateMutation = useUpdateCourseTypeTag()
  const deleteMutation = useDeleteCourseTypeTag()
  const [formOpen, setFormOpen] = useState(false)
  const [editing, setEditing] = useState<CourseTypeTag | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<CourseTypeTag | null>(null)

  const items = listQuery.data?.items ?? []
  const busy = createMutation.isPending || updateMutation.isPending

  async function handleSubmit(payload: CourseTypeTagPayload) {
    try {
      if (editing) {
        await updateMutation.mutateAsync({ id: editing.id, payload })
        pushToast({ tone: 'success', title: 'Type tag updated' })
      } else {
        await createMutation.mutateAsync(payload)
        pushToast({ tone: 'success', title: 'Type tag created' })
      }
      setFormOpen(false)
      setEditing(null)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Could not save type tag',
        description: getErrorMessage(error),
      })
      throw error
    }
  }

  return (
    <CatalogPanel
      title="Types"
      actionLabel="Add type"
      onAdd={() => {
        setEditing(null)
        setFormOpen(true)
      }}
      loading={listQuery.isPending}
      error={listQuery.error}
      empty={!listQuery.isPending && items.length === 0}
      table={
        <table className="catalog-table">
          <thead>
            <tr>
              <th>Label</th>
              <th>Category</th>
              <th aria-label="Actions" />
            </tr>
          </thead>
          <tbody>
            {items.map((tag) => (
              <tr key={tag.id}>
                <td>{tag.label}</td>
                <td className="catalog-table__muted">{tag.category}</td>
                <td className="catalog-table__actions">
                  <button
                    type="button"
                    className="btn"
                    onClick={() => {
                      setEditing(tag)
                      setFormOpen(true)
                    }}
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="btn btn--danger-ghost"
                    onClick={() => setDeleteTarget(tag)}
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      }
      dialogs={
        <>
          <NoteFormDialog
            open={formOpen}
            initial={editing}
            busy={busy}
            onClose={() => {
              setFormOpen(false)
              setEditing(null)
            }}
            onSubmit={handleSubmit}
          />
          <ConfirmDialog
            open={deleteTarget != null}
            title="Delete type tag?"
            message={
              deleteTarget
                ? `Delete “${deleteTarget.label}”? Offerings that already use this type keep their text.`
                : ''
            }
            confirmLabel="Delete"
            busy={deleteMutation.isPending}
            danger
            onCancel={() => setDeleteTarget(null)}
            onConfirm={async () => {
              if (!deleteTarget) return
              try {
                await deleteMutation.mutateAsync(deleteTarget.id)
                pushToast({ tone: 'success', title: 'Type tag deleted' })
                setDeleteTarget(null)
              } catch (error) {
                pushToast({
                  tone: 'danger',
                  title: 'Could not delete type tag',
                  description: getErrorMessage(error),
                })
              }
            }}
          />
        </>
      }
    />
  )
}

function TermFormDialog({
  open,
  initial,
  busy,
  onClose,
  onSubmit,
}: {
  open: boolean
  initial: Term | null
  busy: boolean
  onClose: () => void
  onSubmit: (payload: TermPayload) => Promise<void>
}) {
  const [season, setSeason] = useState<TermSeason>('fall')
  const [year, setYear] = useState(String(new Date().getFullYear()))
  const [status, setStatus] = useState<TermStatus>('draft')
  const [name, setName] = useState('')
  const [formError, setFormError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    if (initial) {
      setSeason(initial.season)
      setYear(String(initial.year))
      setStatus(initial.status)
      setName(initial.name)
    } else {
      const y = new Date().getFullYear()
      setSeason('fall')
      setYear(String(y))
      setStatus('draft')
      setName(`Fall ${y}`)
    }
    setFormError(null)
  }, [open, initial])

  useEffect(() => {
    if (!open || initial) return
    const seasonLabel = season.charAt(0).toUpperCase() + season.slice(1)
    setName(`${seasonLabel} ${year}`)
  }, [season, year, open, initial])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const yearNum = Number(year)
    if (!name.trim() || Number.isNaN(yearNum)) {
      setFormError('Name and year are required.')
      return
    }
    setFormError(null)
    await onSubmit({
      name: name.trim(),
      season,
      year: yearNum,
      status,
      starts_on: null,
      ends_on: null,
    })
  }

  return (
    <FormModal
      open={open}
      title={initial ? 'Edit term' : 'Add term'}
      busy={busy}
      submitLabel={initial ? 'Save changes' : 'Create'}
      formError={formError}
      onClose={onClose}
      onSubmit={handleSubmit}
    >
      <SelectField
        label="Season"
        value={season}
        options={[
          { value: 'fall', label: 'Fall' },
          { value: 'spring', label: 'Spring' },
          { value: 'summer', label: 'Summer' },
        ]}
        onChange={(event) => setSeason(event.target.value as TermSeason)}
      />
      <TextField
        label="Year"
        type="number"
        min={2000}
        max={2100}
        value={year}
        onChange={(event) => setYear(event.target.value)}
      />
      <TextField
        label="Name"
        value={name}
        hint="Defaults from season + year; you can edit it."
        onChange={(event) => setName(event.target.value)}
      />
      <SelectField
        label="Status"
        value={status}
        options={[
          { value: 'draft', label: 'Draft' },
          { value: 'active', label: 'Active' },
          { value: 'archived', label: 'Archived' },
        ]}
        onChange={(event) => setStatus(event.target.value as TermStatus)}
      />
    </FormModal>
  )
}

function ProgramFormDialog({
  open,
  initial,
  departments,
  busy,
  onClose,
  onSubmit,
}: {
  open: boolean
  initial: Program | null
  departments: { value: string; label: string }[]
  busy: boolean
  onClose: () => void
  onSubmit: (payload: ProgramPayload) => Promise<void>
}) {
  const [code, setCode] = useState('')
  const [name, setName] = useState('')
  const [departmentId, setDepartmentId] = useState('')
  const [formError, setFormError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    setCode(initial?.code ?? '')
    setName(initial?.name ?? '')
    setDepartmentId(
      initial?.department_id != null ? String(initial.department_id) : '',
    )
    setFormError(null)
  }, [open, initial])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!code.trim() || !name.trim()) {
      setFormError('Code and name are required.')
      return
    }
    setFormError(null)
    await onSubmit({
      code: code.trim().toUpperCase(),
      name: name.trim(),
      department_id: departmentId ? Number(departmentId) : null,
    })
  }

  return (
    <FormModal
      open={open}
      title={initial ? 'Edit program' : 'Add program'}
      busy={busy}
      submitLabel={initial ? 'Save changes' : 'Create'}
      formError={formError}
      onClose={onClose}
      onSubmit={handleSubmit}
    >
      <TextField
        label="Code"
        value={code}
        hint="Undergrad: CS, SE, AI. Grad: MS, PHD, …"
        onChange={(event) => setCode(event.target.value)}
      />
      <TextField
        label="Name"
        value={name}
        onChange={(event) => setName(event.target.value)}
      />
      <SelectField
        label="Department (optional)"
        value={departmentId}
        options={[{ value: '', label: '— None —' }, ...departments]}
        onChange={(event) => setDepartmentId(event.target.value)}
      />
    </FormModal>
  )
}

function BatchFormDialog({
  open,
  initial,
  programs,
  busy,
  onClose,
  onSubmit,
}: {
  open: boolean
  initial: Batch | null
  programs: Program[]
  busy: boolean
  onClose: () => void
  onSubmit: (payload: BatchPayload) => Promise<void>
}) {
  const [entryYear, setEntryYear] = useState(String(new Date().getFullYear()))
  const [programId, setProgramId] = useState('')
  const [label, setLabel] = useState('')
  const [formError, setFormError] = useState<string | null>(null)

  const programOptions = useMemo(
    () =>
      programs.map((program) => ({
        value: String(program.id),
        label: `${program.code} — ${program.name}`,
      })),
    [programs],
  )

  useEffect(() => {
    if (!open) return
    if (initial) {
      setEntryYear(String(initial.entry_year))
      setProgramId(String(initial.program_id))
      setLabel(initial.label)
    } else {
      setEntryYear(String(new Date().getFullYear()))
      setProgramId(programs[0] ? String(programs[0].id) : '')
      setLabel('')
    }
    setFormError(null)
  }, [open, initial, programs])

  useEffect(() => {
    if (!open || initial) return
    const program = programs.find((item) => String(item.id) === programId)
    if (program && entryYear) {
      setLabel(`Batch ${entryYear} (${program.code})`)
    }
  }, [open, initial, programId, entryYear, programs])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const yearNum = Number(entryYear)
    if (!programId || !label.trim() || Number.isNaN(yearNum)) {
      setFormError('Year, program, and label are required.')
      return
    }
    setFormError(null)
    await onSubmit({
      entry_year: yearNum,
      program_id: Number(programId),
      label: label.trim(),
    })
  }

  return (
    <FormModal
      open={open}
      title={initial ? 'Edit batch' : 'Add batch'}
      busy={busy}
      submitLabel={initial ? 'Save changes' : 'Create'}
      formError={formError}
      onClose={onClose}
      onSubmit={handleSubmit}
    >
      <TextField
        label="Entry year"
        type="number"
        min={2000}
        max={2100}
        value={entryYear}
        onChange={(event) => setEntryYear(event.target.value)}
      />
      <SelectField
        label="Program"
        value={programId}
        options={programOptions}
        placeholder="Select program"
        onChange={(event) => setProgramId(event.target.value)}
      />
      <TextField
        label="Label"
        value={label}
        hint="Shown on Preferences (e.g. Batch 2027 (CS))"
        onChange={(event) => setLabel(event.target.value)}
      />
    </FormModal>
  )
}

function SectionFormDialog({
  open,
  initial,
  programs,
  busy,
  onClose,
  onSubmit,
}: {
  open: boolean
  initial: Section | null
  programs: Program[]
  busy: boolean
  onClose: () => void
  onSubmit: (payload: SectionPayload) => Promise<void>
}) {
  const [code, setCode] = useState('')
  const [programId, setProgramId] = useState('')
  const [studyYear, setStudyYear] = useState('1')
  const [letter, setLetter] = useState('A')
  const [formError, setFormError] = useState<string | null>(null)

  const programOptions = useMemo(
    () =>
      programs.map((program) => ({
        value: String(program.id),
        label: `${program.code} — ${program.name}`,
      })),
    [programs],
  )

  useEffect(() => {
    if (!open) return
    if (initial) {
      setCode(initial.code)
      setProgramId(String(initial.program_id))
      setStudyYear(String(initial.study_year))
      setLetter(initial.section_letter)
    } else {
      setCode('')
      setProgramId(programs[0] ? String(programs[0].id) : '')
      setStudyYear('1')
      setLetter('A')
    }
    setFormError(null)
  }, [open, initial, programs])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const yearNum = Number(studyYear)
    if (!code.trim() || !programId || Number.isNaN(yearNum) || !letter.trim()) {
      setFormError('Code, program, study year, and letter are required.')
      return
    }
    setFormError(null)
    await onSubmit({
      code: code.trim().toUpperCase(),
      program_id: Number(programId),
      study_year: yearNum,
      section_letter: letter.trim().toUpperCase(),
    })
  }

  return (
    <FormModal
      open={open}
      title={initial ? 'Edit section' : 'Add section'}
      busy={busy}
      submitLabel={initial ? 'Save changes' : 'Create'}
      formError={formError}
      onClose={onClose}
      onSubmit={handleSubmit}
    >
      <TextField
        label="Code"
        value={code}
        hint="e.g. BCS-2A, BSE-4B"
        onChange={(event) => setCode(event.target.value)}
      />
      <SelectField
        label="Program"
        value={programId}
        options={programOptions}
        placeholder="Select program"
        onChange={(event) => setProgramId(event.target.value)}
      />
      <TextField
        label="Study year"
        type="number"
        min={1}
        max={16}
        value={studyYear}
        onChange={(event) => setStudyYear(event.target.value)}
      />
      <TextField
        label="Section letter"
        value={letter}
        hint="Single letter A–Z"
        maxLength={1}
        onChange={(event) => setLetter(event.target.value)}
      />
    </FormModal>
  )
}

function NoteFormDialog({
  open,
  initial,
  busy,
  onClose,
  onSubmit,
}: {
  open: boolean
  initial: CourseTypeTag | null
  busy: boolean
  onClose: () => void
  onSubmit: (payload: CourseTypeTagPayload) => Promise<void>
}) {
  const [label, setLabel] = useState('')
  const [formError, setFormError] = useState<string | null>(null)

  useEffect(() => {
    if (!open) return
    setLabel(initial?.label ?? '')
    setFormError(null)
  }, [open, initial])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!label.trim()) {
      setFormError('Label is required.')
      return
    }
    setFormError(null)
    await onSubmit({ label: label.trim() })
  }

  return (
    <FormModal
      open={open}
      title={initial ? 'Edit type' : 'Add type'}
      busy={busy}
      submitLabel={initial ? 'Save changes' : 'Create'}
      formError={formError}
      onClose={onClose}
      onSubmit={handleSubmit}
    >
      <TextField
        label="Label"
        value={label}
        hint="Shown in Preferences Type dropdown (e.g. BS CS Elec., MS Core)."
        onChange={(event) => setLabel(event.target.value)}
      />
    </FormModal>
  )
}
