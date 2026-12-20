import {
  memo,
  startTransition,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { Modal } from '@/components/Modal'
import { AssigneeCombobox } from '@/components/AssigneeCombobox'
import { EmptyState } from '@/components/EmptyState'
import { ErrorState } from '@/components/ErrorState'
import { LoadingSpinner } from '@/components/LoadingSpinner'
import { MultiCheckSelect } from '@/components/MultiCheckSelect'
import { SelectField } from '@/components/SelectField'
import { useToast } from '@/context/ToastProvider'
import {
  useCopyPreferenceBoard,
  useCreatePreferenceOffering,
  useDeletePreferenceOfferings,
  usePreferenceBoard,
  useReorderPreferenceBoard,
  useUnassignPreferences,
  useUpdatePreferenceBoardRow,
} from '@/hooks/usePreferenceBoard'
import { useBatchesList } from '@/hooks/useCatalog'
import { useSectionsList } from '@/hooks/useSections'
import { useWorkingTerm } from '@/context/WorkingTermProvider'
import { useTermsList } from '@/hooks/useTerms'
import { AddOfferingDialog } from '@/pages/preferences/AddOfferingDialog'
import type { EditOfferingSubmit } from '@/pages/preferences/AddOfferingDialog'
import { CopyFromTermDialog } from '@/pages/preferences/CopyFromTermDialog'
import { TeachingLoadPopover } from '@/pages/preferences/TeachingLoadPopover'
import {
  INVALID_STUDENT_COUNT_MESSAGE,
  parseExpectedStudents,
} from '@/pages/preferences/studentCount'
import {
  buildTeachingLoadReview,
  type TeachingLoadReview,
} from '@/pages/preferences/teachingLoadReview'
import {
  DepartmentBadge,
  departmentBadgeModifier,
} from '@/components/DepartmentBadge'
import {
  COURSE_KIND_FILTER_OPTIONS,
  matchesCourseKindFilter,
  type CourseKindFilter,
} from '@/utils/courseKind'
import {
  COURSE_TYPE_CATEGORY_FILTER_OPTIONS,
  matchesCourseTypeCategoryFilter,
  matchesCourseTypeNoteFilter,
  PREFERENCES_CATEGORY_FILTER_OPTIONS,
  type CourseTypeCategoryFilter,
} from '@/utils/courseTypeCategory'
import {
  getErrorMessage,
  preferencesApi,
  type OfferingGroup,
  type PreferenceAssigneeOption,
  type PreferenceBoardGroup,
  type PreferenceBoardRow,
  type PreferenceBoardRowUpdate,
  type PreferenceLoadStatus,
  type PreferencePayload,
  type Section,
} from '@/services'
import { compareCatalogCodes } from '@/utils/catalogOrder'
import { downloadBlob } from '@/utils/downloadBlob'
import { downloadSavedBackup } from '@/utils/serverBackupDownload'
import './PreferencesPage.css'

const VIEW_ALL = '__all__'
const REPEAT_VIEW = '__repeats__'
const MS_CS_VIEW = '__ms_cs__'
const MS_DS_VIEW = '__ms_ds__'

function isMsOfferingGroup(group: string): boolean {
  return group === 'ms_cs' || group === 'ms_ds' || group === 'graduate'
}

function isSyntheticGroup(group: { offering_group: string }): boolean {
  return group.offering_group === 'repeat' || isMsOfferingGroup(group.offering_group)
}

const EMPTY_REGULAR_STARTER: PreferenceBoardGroup = {
  batch_id: null,
  batch_label: 'Course offering',
  program_code: null,
  entry_year: null,
  offering_group: 'regular',
  rows: [],
}

const EMPTY_REPEAT_STARTER: PreferenceBoardGroup = {
  batch_id: null,
  batch_label: 'Repeated courses & labs',
  program_code: null,
  entry_year: null,
  offering_group: 'repeat',
  rows: [],
}

const EMPTY_MS_CS_STARTER: PreferenceBoardGroup = {
  batch_id: null,
  batch_label: 'MS (CS) Courses',
  program_code: null,
  entry_year: null,
  offering_group: 'ms_cs',
  rows: [],
}

const EMPTY_MS_DS_STARTER: PreferenceBoardGroup = {
  batch_id: null,
  batch_label: 'MS (DS) Courses',
  program_code: null,
  entry_year: null,
  offering_group: 'ms_ds',
  rows: [],
}

export function PreferencesPage() {
  const { pushToast } = useToast()
  const { resolveDefaultTermId } = useWorkingTerm()
  const termsQuery = useTermsList()
  const terms = termsQuery.data?.items ?? []
  const [termId, setTermId] = useState<string>('')

  const effectiveTermId = useMemo(() => {
    if (termId) {
      return Number(termId)
    }
    return resolveDefaultTermId(terms)
  }, [termId, terms, resolveDefaultTermId])

  const boardQuery = usePreferenceBoard(effectiveTermId)
  const { mutateAsync: updateRowAsync } =
    useUpdatePreferenceBoardRow(effectiveTermId)
  const { mutateAsync: createOfferingAsync, isPending: createOfferingPending } =
    useCreatePreferenceOffering(effectiveTermId)
  const { mutateAsync: deleteOfferingsAsync, isPending: deleteOfferingsPending } =
    useDeletePreferenceOfferings(effectiveTermId)
  const { mutateAsync: reorderBoardAsync, isPending: reorderBoardPending } =
    useReorderPreferenceBoard(effectiveTermId)
  const unassignPreferences = useUnassignPreferences(effectiveTermId)
  const copyBoard = useCopyPreferenceBoard(effectiveTermId)
  const sectionsQuery = useSectionsList()
  const sections = sectionsQuery.data?.items ?? []
  const batchesQuery = useBatchesList({ limit: 200 })
  const batches = batchesQuery.data?.items ?? []

  const [yearFilter, setYearFilter] = useState<string[]>([])
  const [programFilter, setProgramFilter] = useState<string[]>([])
  const [kindFilter, setKindFilter] = useState<CourseKindFilter>('all')
  const [typeCategoryFilter, setTypeCategoryFilter] =
    useState<CourseTypeCategoryFilter>('')
  const [typeNoteFilter, setTypeNoteFilter] = useState('')
  const [pref1DepartmentFilter, setPref1DepartmentFilter] = useState('')
  const [viewModeOverride, setViewModeOverride] = useState<string>(VIEW_ALL)
  const [stickyHidden, setStickyHidden] = useState(false)
  const lastScrollYRef = useRef(0)
  const [addTarget, setAddTarget] = useState<PreferenceBoardGroup | null>(null)
  const [addKindChooserOpen, setAddKindChooserOpen] = useState(false)
  const [editRow, setEditRow] = useState<PreferenceBoardRow | null>(null)
  const [bulkDeleteIds, setBulkDeleteIds] = useState<number[] | null>(null)
  const [selectedIds, setSelectedIds] = useState<Set<number>>(() => new Set())
  const [unassignConfirm, setUnassignConfirm] = useState<{
    offeringIds: number[] | null
    clearPref1: boolean
    clearPref2: boolean
  } | null>(null)
  const [savingIds, setSavingIds] = useState<Set<number>>(() => new Set())
  const [importPendingFile, setImportPendingFile] = useState<File | null>(null)
  const [importBusy, setImportBusy] = useState(false)
  const [exportBusy, setExportBusy] = useState(false)
  const [exportFormatOpen, setExportFormatOpen] = useState(false)
  const [pageHelpOpen, setPageHelpOpen] = useState(false)
  const [moreOpen, setMoreOpen] = useState(false)
  const [filtersPanelOpen, setFiltersPanelOpen] = useState(false)
  const [importInfoOpen, setImportInfoOpen] = useState(false)
  const [exportInfoOpen, setExportInfoOpen] = useState(false)
  const [unassignInfoOpen, setUnassignInfoOpen] = useState(false)
  const [copyDialogOpen, setCopyDialogOpen] = useState(false)
  const [copySourceTermId, setCopySourceTermId] = useState<number | null>(null)
  const importFileRef = useRef<HTMLInputElement>(null)
  const pageHelpRef = useRef<HTMLSpanElement>(null)
  const moreMenuRef = useRef<HTMLDivElement>(null)
  const importInfoRef = useRef<HTMLSpanElement>(null)
  const exportInfoRef = useRef<HTMLSpanElement>(null)
  const unassignInfoRef = useRef<HTMLSpanElement>(null)

  useEffect(() => {
    if (
      !pageHelpOpen &&
      !moreOpen &&
      !importInfoOpen &&
      !exportInfoOpen &&
      !unassignInfoOpen
    ) {
      return
    }
    function onPointerDown(event: MouseEvent) {
      const target = event.target as Node
      if (pageHelpOpen && pageHelpRef.current && !pageHelpRef.current.contains(target)) {
        setPageHelpOpen(false)
      }
      if (moreOpen && moreMenuRef.current && !moreMenuRef.current.contains(target)) {
        setMoreOpen(false)
        setImportInfoOpen(false)
        setExportInfoOpen(false)
        setUnassignInfoOpen(false)
      }
      if (
        importInfoOpen &&
        importInfoRef.current &&
        !importInfoRef.current.contains(target)
      ) {
        setImportInfoOpen(false)
      }
      if (
        exportInfoOpen &&
        exportInfoRef.current &&
        !exportInfoRef.current.contains(target)
      ) {
        setExportInfoOpen(false)
      }
      if (
        unassignInfoOpen &&
        unassignInfoRef.current &&
        !unassignInfoRef.current.contains(target)
      ) {
        setUnassignInfoOpen(false)
      }
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setPageHelpOpen(false)
        setMoreOpen(false)
        setImportInfoOpen(false)
        setExportInfoOpen(false)
        setUnassignInfoOpen(false)
      }
    }
    document.addEventListener('mousedown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('mousedown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [pageHelpOpen, moreOpen, importInfoOpen, exportInfoOpen, unassignInfoOpen])

  // Defer the heavy board tree so route chrome can paint on the first navigation frame.
  const [boardPaintReady, setBoardPaintReady] = useState(false)

  useEffect(() => {
    let cancelled = false
    const frame = requestAnimationFrame(() => {
      startTransition(() => {
        if (!cancelled) {
          setBoardPaintReady(true)
        }
      })
    })
    return () => {
      cancelled = true
      cancelAnimationFrame(frame)
    }
  }, [])

  useEffect(() => {
    lastScrollYRef.current = window.scrollY

    const onScroll = () => {
      const y = window.scrollY
      const delta = y - lastScrollYRef.current
      if (y < 72) {
        setStickyHidden(false)
      } else if (delta > 6) {
        setStickyHidden(true)
      } else if (delta < -6) {
        setStickyHidden(false)
      }
      lastScrollYRef.current = y
    }

    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const groups = boardQuery.data?.groups ?? []

  const pref1DepartmentOptions = useMemo(
    () => [
      { value: '', label: 'All' },
      { value: 'CS', label: 'CS' },
      { value: 'SH', label: 'S & H (H&S)' },
      { value: 'EE_CE', label: 'EE & CE' },
    ],
    [],
  )

  const assigneeDepartmentById = useMemo(() => {
    const map = new Map<number, string>()
    for (const option of boardQuery.data?.assignee_options ?? []) {
      if (option.department_code) {
        map.set(option.id, option.department_code)
      }
    }
    return map
  }, [boardQuery.data?.assignee_options])

  const yearOptions = useMemo(() => {
    const years = new Set<number>()
    for (const group of groups) {
      if (isSyntheticGroup(group)) {
        for (const row of group.rows) {
          if (row.batch_entry_year != null) {
            years.add(row.batch_entry_year)
          }
        }
        continue
      }
      if (group.entry_year != null) {
        years.add(group.entry_year)
      }
    }
    return Array.from(years).sort((a, b) => a - b)
  }, [groups])

  const filteredGroups = useMemo(() => {
    const yearSet = new Set(yearFilter)
    const programSet = new Set(programFilter)
    const yearsActive = yearSet.size > 0
    const programsActive = programSet.size > 0

    const rowMatchesFilters = (row: PreferenceBoardRow) => {
      if (!matchesCourseKindFilter(row.course_code, kindFilter)) {
        return false
      }
      if (!matchesCourseTypeCategoryFilter(row.note, typeCategoryFilter)) {
        return false
      }
      if (!matchesCourseTypeNoteFilter(row.note, typeNoteFilter)) {
        return false
      }
      if (pref1DepartmentFilter) {
        if (row.pref1_assignee_id == null) {
          return false
        }
        const dept = assigneeDepartmentById.get(row.pref1_assignee_id) ?? ''
        if (dept !== pref1DepartmentFilter) {
          return false
        }
      }
      return true
    }

    const rowFiltersActive =
      kindFilter !== 'all' ||
      Boolean(typeCategoryFilter) ||
      Boolean(typeNoteFilter) ||
      Boolean(pref1DepartmentFilter)

    return groups
      .map((group) => {
        if (isSyntheticGroup(group)) {
          if (isMsOfferingGroup(group.offering_group)) {
            // MS rows have no undergrad batch — hide when year/program filters active.
            if (yearsActive || programsActive) {
              return { ...group, rows: [] }
            }
            return { ...group, rows: group.rows.filter(rowMatchesFilters) }
          }
          const rows = group.rows.filter((row) => {
            if (
              yearsActive &&
              !yearSet.has(String(row.batch_entry_year ?? ''))
            ) {
              return false
            }
            if (
              programsActive &&
              !programSet.has(row.batch_program_code ?? '')
            ) {
              return false
            }
            return rowMatchesFilters(row)
          })
          return { ...group, rows }
        }
        if (yearsActive && !yearSet.has(String(group.entry_year ?? ''))) {
          return null
        }
        if (programsActive && !programSet.has(group.program_code ?? '')) {
          return null
        }
        const rows = group.rows.filter(rowMatchesFilters)
        if (rowFiltersActive) {
          return { ...group, rows }
        }
        return group
      })
      .filter((group): group is PreferenceBoardGroup => {
        if (group == null) {
          return false
        }
        if (isSyntheticGroup(group)) {
          // Never keep empty Repeat/MS shells on the main board.
          return group.rows.length > 0
        }
        if (rowFiltersActive && group.rows.length === 0) {
          return false
        }
        return true
      })
  }, [
    groups,
    yearFilter,
    programFilter,
    kindFilter,
    typeCategoryFilter,
    typeNoteFilter,
    pref1DepartmentFilter,
    assigneeDepartmentById,
  ])

  useEffect(() => {
    setSelectedIds(new Set())
    setBulkDeleteIds(null)
  }, [
    effectiveTermId,
    yearFilter,
    programFilter,
    kindFilter,
    typeCategoryFilter,
    typeNoteFilter,
    pref1DepartmentFilter,
  ])

  const toggleRowSelected = useCallback((id: number, selected: boolean) => {
    setSelectedIds((prev) => {
      const isSelected = prev.has(id)
      if (selected === isSelected) {
        return prev
      }
      const next = new Set(prev)
      if (selected) {
        next.add(id)
      } else {
        next.delete(id)
      }
      return next
    })
  }, [])

  const toggleGroupSelected = useCallback((rowIds: number[], selected: boolean) => {
    setSelectedIds((prev) => {
      let changed = false
      const next = new Set(prev)
      for (const id of rowIds) {
        if (selected) {
          if (!next.has(id)) {
            next.add(id)
            changed = true
          }
        } else if (next.delete(id)) {
          changed = true
        }
      }
      return changed ? next : prev
    })
  }, [])

  const clearSelectedIds = useCallback(() => {
    setSelectedIds((prev) => (prev.size === 0 ? prev : new Set()))
  }, [])

  const viewOptions = useMemo(() => {
    const seen = new Set<string>()
    const labels: string[] = []
    for (const group of filteredGroups) {
      if (isSyntheticGroup(group)) {
        continue
      }
      if (!seen.has(group.batch_label)) {
        seen.add(group.batch_label)
        labels.push(group.batch_label)
      }
    }
    return labels
  }, [filteredGroups])

  const effectiveViewMode = useMemo(() => {
    if (
      viewModeOverride === VIEW_ALL ||
      viewModeOverride === REPEAT_VIEW ||
      viewModeOverride === MS_CS_VIEW ||
      viewModeOverride === MS_DS_VIEW
    ) {
      return viewModeOverride
    }
    if (viewOptions.includes(viewModeOverride)) {
      return viewModeOverride
    }
    return VIEW_ALL
  }, [viewModeOverride, viewOptions])

  const visibleGroups = useMemo(() => {
    if (effectiveViewMode === VIEW_ALL) {
      return filteredGroups
    }
    if (effectiveViewMode === REPEAT_VIEW) {
      const repeatGroups = filteredGroups.filter(
        (group) => group.offering_group === 'repeat',
      )
      // View filter may show an empty shell so Add repeat stays reachable.
      return repeatGroups.length > 0 ? repeatGroups : [EMPTY_REPEAT_STARTER]
    }
    if (effectiveViewMode === MS_CS_VIEW) {
      const msGroups = filteredGroups.filter(
        (group) =>
          group.offering_group === 'ms_cs' || group.offering_group === 'graduate',
      )
      return msGroups.length > 0 ? msGroups : [EMPTY_MS_CS_STARTER]
    }
    if (effectiveViewMode === MS_DS_VIEW) {
      const msGroups = filteredGroups.filter(
        (group) => group.offering_group === 'ms_ds',
      )
      return msGroups.length > 0 ? msGroups : [EMPTY_MS_DS_STARTER]
    }
    return filteredGroups.filter(
      (group) =>
        !isSyntheticGroup(group) && group.batch_label === effectiveViewMode,
    )
  }, [filteredGroups, effectiveViewMode])

  const repeatAddTarget = useMemo(
    () =>
      groups.find((group) => group.offering_group === 'repeat') ??
      EMPTY_REPEAT_STARTER,
    [groups],
  )
  const msCsAddTarget = useMemo(
    () =>
      groups.find(
        (group) =>
          group.offering_group === 'ms_cs' || group.offering_group === 'graduate',
      ) ?? EMPTY_MS_CS_STARTER,
    [groups],
  )
  const msDsAddTarget = useMemo(
    () =>
      groups.find((group) => group.offering_group === 'ms_ds') ??
      EMPTY_MS_DS_STARTER,
    [groups],
  )

  const openAddKindChooser = useCallback(() => {
    setAddKindChooserOpen(true)
  }, [])

  const chooseAddOfferingKind = useCallback(
    (kind: 'regular' | 'repeat' | 'ms_cs' | 'ms_ds') => {
      setAddKindChooserOpen(false)
      if (kind === 'regular') {
        setAddTarget(EMPTY_REGULAR_STARTER)
        return
      }
      if (kind === 'repeat') {
        setAddTarget(repeatAddTarget)
        return
      }
      if (kind === 'ms_cs') {
        setAddTarget(msCsAddTarget)
        return
      }
      setAddTarget(msDsAddTarget)
    },
    [repeatAddTarget, msCsAddTarget, msDsAddTarget],
  )

  const termOptions = useMemo(
    () =>
      terms.map((term) => ({
        value: String(term.id),
        label: term.name,
      })),
    [terms],
  )

  const currentOfferingCount = useMemo(() => {
    if (!boardQuery.data) {
      return 0
    }
    return boardQuery.data.groups.reduce((total, group) => total + group.rows.length, 0)
  }, [boardQuery.data])

  const yearSelectOptions = useMemo(
    () => yearOptions.map((year) => ({ value: String(year), label: String(year) })),
    [yearOptions],
  )

  const programSelectOptions = useMemo(() => {
    const codes = new Set<string>()
    for (const group of groups) {
      if (isSyntheticGroup(group)) {
        for (const row of group.rows) {
          if (row.batch_program_code) {
            codes.add(row.batch_program_code)
          }
        }
        continue
      }
      if (group.program_code) {
        codes.add(group.program_code)
      }
    }
    return Array.from(codes)
      .sort(compareCatalogCodes)
      .map((code) => ({ value: code, label: code }))
  }, [groups])

  const typeNoteSelectOptions = useMemo(() => {
    const notes = new Set<string>()
    for (const note of boardQuery.data?.note_options ?? []) {
      if (note.trim()) {
        notes.add(note.trim())
      }
    }
    for (const group of groups) {
      for (const row of group.rows) {
        if (row.note?.trim()) {
          notes.add(row.note.trim())
        }
      }
    }
    return [
      { value: '', label: 'All' },
      ...Array.from(notes)
        .sort((a, b) => a.localeCompare(b, undefined, { sensitivity: 'base' }))
        .map((note) => ({ value: note, label: note })),
    ]
  }, [boardQuery.data?.note_options, groups])

  const viewModeSelectOptions = useMemo(
    () => [
      { value: VIEW_ALL, label: 'All' },
      { value: REPEAT_VIEW, label: 'Repeated courses & labs' },
      { value: MS_CS_VIEW, label: 'MS (CS) Courses' },
      { value: MS_DS_VIEW, label: 'MS (DS) Courses' },
      ...viewOptions.map((label) => ({ value: label, label })),
    ],
    [viewOptions],
  )

  const moreFiltersActiveCount = [
    typeCategoryFilter,
    typeNoteFilter,
    pref1DepartmentFilter,
    kindFilter !== 'all' ? kindFilter : '',
    effectiveViewMode !== VIEW_ALL ? effectiveViewMode : '',
  ].filter(Boolean).length

  const filtersActive = Boolean(
    yearFilter.length > 0 ||
      programFilter.length > 0 ||
      moreFiltersActiveCount > 0,
  )

  function clearMoreFilters() {
    setKindFilter('all')
    setTypeCategoryFilter('')
    setTypeNoteFilter('')
    setPref1DepartmentFilter('')
    setViewModeOverride(VIEW_ALL)
  }

  function clearBoardFilters() {
    setYearFilter([])
    setProgramFilter([])
    clearMoreFilters()
  }

  const activeFilterSummary = useMemo(() => {
    const parts: string[] = []
    if (yearFilter.length > 0) {
      parts.push(
        yearFilter.length === 1
          ? `Year ${yearFilter[0]}`
          : `Years ${yearFilter.join(', ')}`,
      )
    }
    if (programFilter.length > 0) {
      parts.push(programFilter.join(', '))
    }
    if (pref1DepartmentFilter) {
      parts.push(
        pref1DepartmentOptions.find((o) => o.value === pref1DepartmentFilter)
          ?.label ?? pref1DepartmentFilter,
      )
    }
    if (typeCategoryFilter) {
      parts.push(
        PREFERENCES_CATEGORY_FILTER_OPTIONS.find((o) => o.value === typeCategoryFilter)
          ?.label ??
          COURSE_TYPE_CATEGORY_FILTER_OPTIONS.find((o) => o.value === typeCategoryFilter)
            ?.label ??
          typeCategoryFilter,
      )
    }
    if (typeNoteFilter) parts.push(typeNoteFilter)
    if (kindFilter !== 'all') {
      parts.push(
        COURSE_KIND_FILTER_OPTIONS.find((o) => o.value === kindFilter)?.label ??
          kindFilter,
      )
    }
    if (effectiveViewMode === REPEAT_VIEW) {
      parts.push('Repeats')
    } else if (effectiveViewMode === MS_CS_VIEW) {
      parts.push('MS (CS)')
    } else if (effectiveViewMode === MS_DS_VIEW) {
      parts.push('MS (DS)')
    } else if (effectiveViewMode !== VIEW_ALL) {
      parts.push(effectiveViewMode)
    }
    return parts
  }, [
    yearFilter,
    programFilter,
    pref1DepartmentFilter,
    pref1DepartmentOptions,
    typeCategoryFilter,
    typeNoteFilter,
    kindFilter,
    effectiveViewMode,
  ])

  const saveRow = useCallback(
    async (id: number, payload: PreferenceBoardRowUpdate) => {
      setSavingIds((prev) => {
        if (prev.has(id)) {
          return prev
        }
        const next = new Set(prev)
        next.add(id)
        return next
      })
      try {
        await updateRowAsync({ id, payload })
      } catch (error) {
        pushToast({
          tone: 'danger',
          title: 'Could not save preference',
          description: getErrorMessage(error),
        })
      } finally {
        setSavingIds((prev) => {
          if (!prev.has(id)) {
            return prev
          }
          const next = new Set(prev)
          next.delete(id)
          return next
        })
      }
    },
    [pushToast, updateRowAsync],
  )


  const handleCreate = useCallback(
    async (payload: PreferencePayload) => {
      try {
        await createOfferingAsync(payload)
        setAddTarget(null)
        pushToast({
          tone: 'success',
          title:
            payload.offering_group === 'ms_cs' ||
            payload.offering_group === 'ms_ds' ||
            payload.offering_group === 'graduate'
              ? 'MS course added'
              : payload.offering_group === 'repeat'
                ? 'Repeat offering added'
                : 'Course added',
          description: 'The offering was saved to the database.',
        })
      } catch (error) {
        pushToast({
          tone: 'danger',
          title:
            payload.offering_group === 'ms_cs' ||
            payload.offering_group === 'ms_ds' ||
            payload.offering_group === 'graduate'
              ? 'Could not add MS course'
              : payload.offering_group === 'repeat'
                ? 'Could not add repeat'
                : 'Could not add course',
          description: getErrorMessage(error),
        })
        throw error
      }
    },
    [createOfferingAsync, pushToast],
  )

  const handleBulkDeleteConfirm = useCallback(async () => {
    if (!bulkDeleteIds || bulkDeleteIds.length === 0) {
      return
    }
    const ids = bulkDeleteIds
    setBulkDeleteIds(null)
    clearSelectedIds()
    try {
      const result = await deleteOfferingsAsync(ids)
      const deleted = result.deletedIds.length
      const failed = result.failedIds.length
      const requested = result.requestedIds.length

      if (failed === 0) {
        pushToast({
          tone: 'success',
          title: deleted === 1 ? 'Course removed' : 'Courses removed',
          description: `${deleted} course${deleted === 1 ? '' : 's'} deleted from Preferences.`,
        })
        return
      }

      if (deleted === 0) {
        pushToast({
          tone: 'danger',
          title: 'Could not remove courses',
          description: getErrorMessage(result.firstError),
        })
        return
      }

      pushToast({
        tone: 'info',
        title: 'Some courses could not be removed',
        description: `Deleted ${deleted} of ${requested} courses. ${failed} course${
          failed === 1 ? '' : 's'
        } could not be deleted. ${getErrorMessage(result.firstError)}`,
      })
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Could not remove courses',
        description: getErrorMessage(error),
      })
    }
  }, [bulkDeleteIds, clearSelectedIds, deleteOfferingsAsync, pushToast])

  const handleUnassignConfirm = useCallback(async () => {
    if (!unassignConfirm || effectiveTermId == null) {
      return
    }
    const { offeringIds, clearPref1, clearPref2 } = unassignConfirm
    setUnassignConfirm(null)
    try {
      const result = await unassignPreferences.mutateAsync({
        offering_ids: offeringIds,
        clear_pref1: clearPref1,
        clear_pref2: clearPref2,
      })
      clearSelectedIds()
      const ranks = [
        clearPref1 ? 'Pref 1' : null,
        clearPref2 ? 'Pref 2' : null,
      ]
        .filter(Boolean)
        .join(' & ')
      pushToast({
        tone: 'success',
        title: `${ranks} cleared`,
        description:
          offeringIds == null
            ? `Unassigned ${ranks} on the whole board (${result.offerings_touched} offerings).`
            : `Unassigned ${ranks} on ${result.offerings_touched} selected offering${
                result.offerings_touched === 1 ? '' : 's'
              }.`,
      })
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Could not unassign preferences',
        description: getErrorMessage(error),
      })
    }
  }, [
    clearSelectedIds,
    effectiveTermId,
    pushToast,
    unassignConfirm,
    unassignPreferences,
  ])

  const handleReorder = useCallback(
    async (
      batchId: number | null,
      orderedIds: number[],
      offeringGroup?: OfferingGroup | null,
    ) => {
      if (effectiveTermId == null) {
        return
      }
      try {
        await reorderBoardAsync({
          term_id: effectiveTermId,
          batch_id: batchId,
          offering_group: offeringGroup ?? null,
          ordered_ids: orderedIds,
        })
      } catch (error) {
        pushToast({
          tone: 'danger',
          title: 'Could not reorder courses',
          description: getErrorMessage(error),
        })
      }
    },
    [effectiveTermId, pushToast, reorderBoardAsync],
  )

  const handleAddGroup = useCallback((group: PreferenceBoardGroup) => {
    setEditRow(null)
    setAddTarget(group)
  }, [])

  const handleRemoveSelected = useCallback((ids: number[]) => {
    setBulkDeleteIds(ids)
  }, [])

  const handleEditSelected = useCallback(
    (ids: number[]) => {
      if (ids.length !== 1) {
        pushToast({
          tone: 'danger',
          title: 'Select one course to edit',
          description: 'Editing works on a single selected row at a time.',
        })
        return
      }
      const targetId = ids[0]
      const row = groups
        .flatMap((group) => group.rows)
        .find((item) => item.id === targetId)
      if (!row) {
        pushToast({
          tone: 'danger',
          title: 'Course not found',
          description: 'Refresh the board and try again.',
        })
        return
      }
      setAddTarget(null)
      setEditRow(row)
    },
    [groups, pushToast],
  )

  const handleUpdateOffering = useCallback(
    async ({ id, payload }: EditOfferingSubmit) => {
      try {
        await updateRowAsync({ id, payload })
        setEditRow(null)
        clearSelectedIds()
        pushToast({
          tone: 'success',
          title: 'Course updated',
          description: 'The offering was saved to the database.',
        })
      } catch (error) {
        pushToast({
          tone: 'danger',
          title: 'Could not update course',
          description: getErrorMessage(error),
        })
        throw error
      }
    },
    [clearSelectedIds, pushToast, updateRowAsync],
  )

  async function handleDownloadBoard() {
    if (effectiveTermId == null) {
      return
    }
    setExportBusy(true)
    try {
      const result = await preferencesApi.exportBoard(effectiveTermId)
      setExportFormatOpen(false)
      pushToast(
        await downloadSavedBackup(
          result,
          preferencesApi.downloadBackup,
          'Preferences exported',
        ),
      )
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Export failed',
        description: getErrorMessage(error),
      })
    } finally {
      setExportBusy(false)
    }
  }

  function triggerBlobDownload(blob: Blob, filename: string) {
    downloadBlob(blob, filename)
  }

  async function handleDownloadOfferingsExcel() {
    if (effectiveTermId == null) {
      return
    }

    let selectedBatch: number | null = null
    let offeringGroup: OfferingGroup | null = null
    if (effectiveViewMode === REPEAT_VIEW) {
      offeringGroup = 'repeat'
    } else if (effectiveViewMode === MS_CS_VIEW) {
      offeringGroup = 'ms_cs'
    } else if (effectiveViewMode === MS_DS_VIEW) {
      offeringGroup = 'ms_ds'
    } else if (effectiveViewMode !== VIEW_ALL) {
      const matched = groups.find(
        (group) =>
          !isSyntheticGroup(group) && group.batch_label === effectiveViewMode,
      )
      selectedBatch = matched?.batch_id ?? null
      offeringGroup = 'regular'
    }

    const selectedDept = pref1DepartmentFilter || null
    const selectedKind =
      kindFilter === 'courses' || kindFilter === 'labs' ? kindFilter : 'both'
    const selectedYears =
      yearFilter.length > 0 ? yearFilter.map((year) => Number(year)) : null

    setExportBusy(true)
    try {
      const blob = await preferencesApi.downloadBoardExcel(effectiveTermId, {
        batchId: selectedBatch,
        departmentCode: selectedDept,
        offeringKind: selectedKind,
        programCodes: programFilter.length > 0 ? programFilter : null,
        entryYears: selectedYears,
        typeCategory: typeCategoryFilter || null,
        typeNote: typeNoteFilter || null,
        offeringGroup,
      })
      const termName = boardQuery.data?.term_name ?? `term_${effectiveTermId}`
      const safeTerm = termName.replace(/[^\w.-]+/g, '_').replace(/^_|_$/g, '') || 'term'
      const parts = [`offerings_${safeTerm}`]
      if (selectedDept) parts.push(selectedDept.replace(/[^\w.-]+/g, '_'))
      if (programFilter.length > 0) {
        parts.push(programFilter.join('-').replace(/[^\w.-]+/g, '_'))
      }
      if (typeCategoryFilter) parts.push(typeCategoryFilter)
      if (selectedKind !== 'both') parts.push(selectedKind)
      if (effectiveViewMode !== VIEW_ALL) {
        parts.push(effectiveViewMode.replace(/[^\w.-]+/g, '_').replace(/^_|_$/g, ''))
      }
      triggerBlobDownload(blob, `${parts.join('_')}.xlsx`)
      setExportFormatOpen(false)
      pushToast({
        tone: 'success',
        title: 'Offerings Excel downloaded',
        description:
          activeFilterSummary.length > 0
            ? `Filters: ${activeFilterSummary.join(' · ')}.`
            : 'Full board for this term.',
      })
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Excel export failed',
        description: getErrorMessage(error),
      })
    } finally {
      setExportBusy(false)
    }
  }

  async function handleImportConfirm() {
    if (effectiveTermId == null || !importPendingFile) {
      return
    }
    setImportBusy(true)
    try {
      const report = await preferencesApi.importBoard(effectiveTermId, importPendingFile)
      setImportPendingFile(null)
      await boardQuery.refetch()
      const warnCount = report.warnings.length
      const skipCount = report.skipped.length
      pushToast({
        tone: skipCount > 0 || warnCount > 0 ? 'info' : 'success',
        title: 'Preferences imported',
        description: `Replaced board: ${report.created} created, ${report.removed} removed${
          skipCount ? `, ${skipCount} skipped` : ''
        }${warnCount ? `, ${warnCount} assignee warnings` : ''}.`,
      })
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Import failed',
        description: getErrorMessage(error),
      })
    } finally {
      setImportBusy(false)
    }
  }

  async function handleCopyConfirm() {
    if (effectiveTermId == null || copySourceTermId == null) {
      return
    }
    try {
      const report = await copyBoard.mutateAsync({
        source_term_id: copySourceTermId,
        target_term_id: effectiveTermId,
      })
      setCopySourceTermId(null)
      setCopyDialogOpen(false)
      pushToast({
        tone: 'success',
        title: 'Preferences copied',
        description: `Copied from ${report.source_term_name ?? 'source term'}: ${
          report.created
        } created, ${report.removed} removed.`,
      })
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Copy failed',
        description: getErrorMessage(error),
      })
    }
  }

  const boardBusy = copyBoard.isPending || importBusy || exportBusy

  const currentTermName =
    boardQuery.data?.term_name ??
    terms.find((term) => term.id === effectiveTermId)?.name ??
    (effectiveTermId != null ? `Term ${effectiveTermId}` : 'this term')

  const copySourceTermName =
    terms.find((term) => term.id === copySourceTermId)?.name ??
    (copySourceTermId != null ? `Term ${copySourceTermId}` : '')

  const canAddOfferings =
    effectiveTermId != null && Boolean(boardQuery.data) && !boardBusy

  return (
    <section className="preferences-page">
      <div
        className={`preferences-page__sticky${
          stickyHidden ? ' preferences-page__sticky--hidden' : ''
        }`}
      >
        <div className="preferences-page__chrome">
          <div className="preferences-page__title-row">
            <h2 className="preferences-page__title">Preferences</h2>
            <span className="preferences-info" ref={pageHelpRef}>
              <button
                type="button"
                className="preferences-info__btn"
                aria-label="How Preferences works"
                aria-expanded={pageHelpOpen}
                aria-controls="preferences-page-help"
                title="How Preferences works"
                onClick={() => {
                  setPageHelpOpen((open) => !open)
                  setMoreOpen(false)
                }}
              >
                i
              </button>
              {pageHelpOpen ? (
                <div
                  id="preferences-page-help"
                  className="preferences-info__popover"
                  role="dialog"
                  aria-label="How Preferences works"
                >
                  <p className="preferences-info__title">Preferences board</p>
                  <ul className="preferences-info__list">
                    <li>
                      Offerings are per term; batches and programs come from Catalog
                    </li>
                    <li>
                      Use <strong>Add course</strong> and choose Regular, Repeat,
                      MS (CS), or MS (DS)
                    </li>
                    <li>
                      Load flags use each faculty member&apos;s Max courses
                    </li>
                  </ul>
                </div>
              ) : null}
            </span>
          </div>

          <div className="preferences-page__actions">
            <button
              type="button"
              className="btn btn--primary"
              disabled={!canAddOfferings || createOfferingPending}
              onClick={openAddKindChooser}
            >
              Add course
            </button>

            <div className="preferences-more" ref={moreMenuRef}>
              <button
                type="button"
                className="btn"
                aria-expanded={moreOpen}
                aria-haspopup="menu"
                aria-controls="preferences-more-menu"
                disabled={effectiveTermId == null}
                onClick={() => {
                  setMoreOpen((open) => !open)
                  setPageHelpOpen(false)
                  setImportInfoOpen(false)
                  setExportInfoOpen(false)
                  setUnassignInfoOpen(false)
                }}
              >
                More
              </button>
              {moreOpen ? (
                <div
                  id="preferences-more-menu"
                  className="preferences-more__menu"
                  role="menu"
                  aria-label="Board actions"
                >
                  <div className="preferences-more__import" role="none">
                    <button
                      type="button"
                      role="menuitem"
                      className="preferences-more__item"
                      disabled={!boardQuery.data || boardBusy}
                      onClick={() => {
                        setMoreOpen(false)
                        setExportInfoOpen(false)
                        setExportFormatOpen(true)
                      }}
                    >
                      Export
                    </button>
                    <span className="preferences-info" ref={exportInfoRef}>
                      <button
                        type="button"
                        className="preferences-info__btn"
                        aria-label="Export options"
                        aria-expanded={exportInfoOpen}
                        aria-controls="preferences-export-info-popover"
                        title="Export options"
                        onClick={(event) => {
                          event.stopPropagation()
                          setExportInfoOpen((open) => !open)
                          setImportInfoOpen(false)
                          setUnassignInfoOpen(false)
                        }}
                      >
                        i
                      </button>
                      {exportInfoOpen ? (
                        <div
                          id="preferences-export-info-popover"
                          className="preferences-info__popover preferences-info__popover--end"
                          role="dialog"
                          aria-label="Export options"
                        >
                          <p className="preferences-info__title">Export</p>
                          <ul className="preferences-info__list">
                            <li>
                              <strong>Excel</strong> — printable snapshot for the
                              selected term (honors current filters)
                            </li>
                            <li>
                              <strong>JSON</strong> — full board backup you can
                              Import later
                            </li>
                          </ul>
                        </div>
                      ) : null}
                    </span>
                  </div>
                  <div className="preferences-more__import" role="none">
                    <button
                      type="button"
                      role="menuitem"
                      className="preferences-more__item"
                      disabled={boardBusy}
                      onClick={() => {
                        setMoreOpen(false)
                        setImportInfoOpen(false)
                        setExportInfoOpen(false)
                        importFileRef.current?.click()
                      }}
                    >
                      Import
                    </button>
                    <span className="preferences-info" ref={importInfoRef}>
                      <button
                        type="button"
                        className="preferences-info__btn"
                        aria-label="Import file requirements"
                        aria-expanded={importInfoOpen}
                        aria-controls="preferences-import-info-popover"
                        title="Import file requirements"
                        onClick={(event) => {
                          event.stopPropagation()
                          setImportInfoOpen((open) => !open)
                          setExportInfoOpen(false)
                          setUnassignInfoOpen(false)
                        }}
                      >
                        i
                      </button>
                      {importInfoOpen ? (
                        <div
                          id="preferences-import-info-popover"
                          className="preferences-info__popover preferences-info__popover--end"
                          role="dialog"
                          aria-label="Import file requirements"
                        >
                          <p className="preferences-info__title">Import file</p>
                          <ul className="preferences-info__list">
                            <li>
                              File type: <strong>JSON</strong> only (
                              <code>.json</code>)
                            </li>
                            <li>
                              Use a preferences board file from{' '}
                              <strong>Export</strong> → JSON
                            </li>
                            <li>
                              Courses and faculty in the file must already exist on
                              this server
                            </li>
                            <li>
                              Import <strong>replaces</strong> the selected term
                              board
                            </li>
                          </ul>
                        </div>
                      ) : null}
                    </span>
                  </div>
                  <div className="preferences-more__import" role="none">
                    <button
                      type="button"
                      role="menuitem"
                      className="preferences-more__item"
                      disabled={
                        !boardQuery.data ||
                        boardBusy ||
                        unassignPreferences.isPending
                      }
                      onClick={() => {
                        setMoreOpen(false)
                        setUnassignInfoOpen(false)
                        setExportInfoOpen(false)
                        setUnassignConfirm({
                          offeringIds: null,
                          clearPref1: true,
                          clearPref2: true,
                        })
                      }}
                    >
                      Unassign
                    </button>
                    <span className="preferences-info" ref={unassignInfoRef}>
                      <button
                        type="button"
                        className="preferences-info__btn"
                        aria-label="What Unassign does"
                        aria-expanded={unassignInfoOpen}
                        aria-controls="preferences-unassign-info-popover"
                        title="What Unassign does"
                        onClick={(event) => {
                          event.stopPropagation()
                          setUnassignInfoOpen((open) => !open)
                          setImportInfoOpen(false)
                          setExportInfoOpen(false)
                        }}
                      >
                        i
                      </button>
                      {unassignInfoOpen ? (
                        <div
                          id="preferences-unassign-info-popover"
                          className="preferences-info__popover preferences-info__popover--end"
                          role="dialog"
                          aria-label="What Unassign does"
                        >
                          <p className="preferences-info__title">Unassign</p>
                          <ul className="preferences-info__list">
                            <li>
                              Clears <strong>Pref 1</strong> and{' '}
                              <strong>Pref 2</strong> for every offering on this
                              term
                            </li>
                            <li>
                              Courses stay on the board — only faculty assignments
                              are removed
                            </li>
                            <li>
                              To clear selected rows only, use the Unassign buttons
                              above each batch table
                            </li>
                          </ul>
                        </div>
                      ) : null}
                    </span>
                  </div>
                  <button
                    type="button"
                    role="menuitem"
                    className="preferences-more__item"
                    disabled={
                      boardBusy ||
                      terms.filter((term) => term.id !== effectiveTermId).length ===
                        0
                    }
                    onClick={() => {
                      setMoreOpen(false)
                      setCopyDialogOpen(true)
                    }}
                  >
                    Copy from term…
                  </button>
                </div>
              ) : null}
            </div>

            <input
              ref={importFileRef}
              type="file"
              accept="application/json,.json"
              hidden
              onChange={(event) => {
                const file = event.target.files?.[0] ?? null
                event.target.value = ''
                if (file) {
                  setImportPendingFile(file)
                }
              }}
            />
          </div>
        </div>

        <div className="preferences-page__toolbar surface">
          {filtersActive ? (
            <div className="preferences-page__filter-heading">
              <button
                type="button"
                className="btn preferences-page__filter-clear"
                onClick={clearBoardFilters}
              >
                Clear filters
              </button>
            </div>
          ) : null}
          <div className="preferences-page__filter-grid">
            <SelectField
              className="select-field--term"
              label="Term"
              value={termId || (effectiveTermId != null ? String(effectiveTermId) : '')}
              options={termOptions}
              placeholder={termsQuery.isPending ? 'Loading terms…' : 'Select term'}
              onChange={(event) => setTermId(event.target.value)}
            />
            <MultiCheckSelect
              className="select-field--year"
              label="Year"
              values={yearFilter}
              options={yearSelectOptions}
              allLabel="All years"
              onChange={setYearFilter}
            />
            <MultiCheckSelect
              className="select-field--program"
              label="Program"
              values={programFilter}
              options={programSelectOptions}
              allLabel="All programs"
              onChange={setProgramFilter}
            />
            <div className="preferences-page__filter-actions">
              <button
                type="button"
                className={`btn${moreFiltersActiveCount > 0 ? ' btn--primary' : ''}`}
                aria-haspopup="dialog"
                aria-expanded={filtersPanelOpen}
                onClick={() => setFiltersPanelOpen(true)}
              >
                More filters
                {moreFiltersActiveCount > 0 ? (
                  <span className="preferences-page__filter-count">
                    {moreFiltersActiveCount}
                  </span>
                ) : null}
              </button>
            </div>
          </div>
        </div>
      </div>

      {termsQuery.isError ? (
        <ErrorState
          title="Could not load terms"
          error={termsQuery.error}
          onRetry={() => {
            void termsQuery.refetch()
          }}
        />
      ) : null}

      {!termsQuery.isPending && terms.length === 0 ? (
        <EmptyState
          title="No term yet"
          description="Create a term first, then add preference offerings for it. Batches and programs come from Catalog (shared)."
        />
      ) : null}

      {effectiveTermId != null &&
      !boardQuery.isError &&
      (boardQuery.isPending || !boardPaintReady) ? (
        <LoadingSpinner label="Loading preference board…" />
      ) : null}

      {boardQuery.isError ? (
        <ErrorState
          title="Could not load preferences"
          error={boardQuery.error}
          onRetry={() => {
            void boardQuery.refetch()
          }}
        />
      ) : null}

      {boardPaintReady && boardQuery.data && effectiveTermId != null ? (
          <PreferenceBoard
          termId={effectiveTermId}
          groups={visibleGroups}
          allGroups={groups}
          noteOptions={boardQuery.data.note_options}
          assigneeOptions={boardQuery.data.assignee_options}
          sections={sections}
          selectedIds={selectedIds}
          savingIds={savingIds}
          onToggleRow={toggleRowSelected}
          onToggleGroup={toggleGroupSelected}
          onRemoveSelected={handleRemoveSelected}
          onEditSelected={handleEditSelected}
          onUnassignSelected={(ids, clearPref1, clearPref2) => {
            setUnassignConfirm({
              offeringIds: ids,
              clearPref1,
              clearPref2,
            })
          }}
          busy={reorderBoardPending || unassignPreferences.isPending}
          onSave={saveRow}
          onAdd={handleAddGroup}
          onRequestAdd={openAddKindChooser}
          onReorder={handleReorder}
        />
      ) : null}


      {addTarget && effectiveTermId != null ? (
        <AddOfferingDialog
          open
          mode={
            addTarget.offering_group === 'ms_ds'
              ? 'ms_ds'
              : addTarget.offering_group === 'ms_cs' ||
                  addTarget.offering_group === 'graduate'
                ? 'ms_cs'
                : addTarget.offering_group === 'repeat'
                  ? 'repeat'
                  : 'regular'
          }
          termId={effectiveTermId}
          batchId={addTarget.batch_id}
          batchLabel={addTarget.batch_label}
          programCode={addTarget.program_code}
          batches={batches}
          noteOptions={boardQuery.data?.note_options ?? []}
          assigneeOptions={boardQuery.data?.assignee_options ?? []}
          sections={sections}
          busy={createOfferingPending}
          onClose={() => setAddTarget(null)}
          onSubmit={handleCreate}
        />
      ) : null}

      {editRow && effectiveTermId != null ? (
        <AddOfferingDialog
          open
          mode={
            editRow.offering_group === 'ms_ds'
              ? 'ms_ds'
              : editRow.offering_group === 'ms_cs' ||
                  editRow.offering_group === 'graduate'
                ? 'ms_cs'
                : editRow.offering_group === 'repeat'
                  ? 'repeat'
                  : 'regular'
          }
          termId={effectiveTermId}
          editingRow={editRow}
          batchId={editRow.batch_id}
          batchLabel={editRow.batch_label ?? ''}
          programCode={editRow.batch_program_code}
          batches={batches}
          noteOptions={boardQuery.data?.note_options ?? []}
          assigneeOptions={boardQuery.data?.assignee_options ?? []}
          sections={sections}
          busy={savingIds.has(editRow.id)}
          onClose={() => setEditRow(null)}
          onSubmit={async () => undefined}
          onUpdate={handleUpdateOffering}
        />
      ) : null}

      <ConfirmDialog
        open={bulkDeleteIds != null && bulkDeleteIds.length > 0}
        title="Remove selected courses?"
        message={
          bulkDeleteIds && bulkDeleteIds.length > 0
            ? `Delete ${bulkDeleteIds.length} selected course${
                bulkDeleteIds.length === 1 ? '' : 's'
              } from Preferences? This cannot be undone.`
            : ''
        }
        confirmLabel="Remove selected"
        danger
        busy={deleteOfferingsPending}
        onConfirm={() => {
          void handleBulkDeleteConfirm()
        }}
        onCancel={() => setBulkDeleteIds(null)}
      />

      <Modal
        open={addKindChooserOpen}
        title="Add course"
        size="sm"
        onClose={() => setAddKindChooserOpen(false)}
        footer={
          <button
            type="button"
            className="btn"
            onClick={() => setAddKindChooserOpen(false)}
          >
            Cancel
          </button>
        }
      >
        <p className="preferences-add-kind__body">
          What kind of offering do you want to add?
        </p>
        <div className="preferences-add-kind__options">
          <button
            type="button"
            className="btn btn--primary preferences-add-kind__option"
            onClick={() => chooseAddOfferingKind('regular')}
          >
            Regular course
            <span className="preferences-add-kind__hint">
              Pick a batch (CS, SE, AI, …)
            </span>
          </button>
          <button
            type="button"
            className="btn preferences-add-kind__option"
            onClick={() => chooseAddOfferingKind('repeat')}
          >
            Repeat
            <span className="preferences-add-kind__hint">
              Repeated course or lab for a batch
            </span>
          </button>
          <button
            type="button"
            className="btn preferences-add-kind__option"
            onClick={() => chooseAddOfferingKind('ms_cs')}
          >
            MS (CS)
            <span className="preferences-add-kind__hint">
              Computer Science graduate course
            </span>
          </button>
          <button
            type="button"
            className="btn preferences-add-kind__option"
            onClick={() => chooseAddOfferingKind('ms_ds')}
          >
            MS (DS)
            <span className="preferences-add-kind__hint">
              Data Science graduate course
            </span>
          </button>
        </div>
      </Modal>

      <Modal
        open={filtersPanelOpen}
        title="More filters"
        size="sm"
        onClose={() => setFiltersPanelOpen(false)}
        footer={
          <>
            <button
              type="button"
              className="btn"
              disabled={moreFiltersActiveCount === 0}
              onClick={clearMoreFilters}
            >
              Clear
            </button>
            <button
              type="button"
              className="btn btn--primary"
              onClick={() => setFiltersPanelOpen(false)}
            >
              Done
            </button>
          </>
        }
      >
        <div className="preferences-more-filters__grid">
          <SelectField
            label="Pref 1 department"
            value={pref1DepartmentFilter}
            options={pref1DepartmentOptions}
            onChange={(event) => setPref1DepartmentFilter(event.target.value)}
          />
          <SelectField
            label="Core / Elective"
            value={typeCategoryFilter}
            options={PREFERENCES_CATEGORY_FILTER_OPTIONS}
            onChange={(event) =>
              setTypeCategoryFilter(event.target.value as CourseTypeCategoryFilter)
            }
          />
          <SelectField
            label="Type"
            value={typeNoteFilter}
            options={typeNoteSelectOptions}
            onChange={(event) => setTypeNoteFilter(event.target.value)}
          />
          <SelectField
            label="Course kind"
            value={kindFilter}
            options={COURSE_KIND_FILTER_OPTIONS}
            onChange={(event) =>
              setKindFilter(event.target.value as CourseKindFilter)
            }
          />
          <SelectField
            label="Batch"
            value={effectiveViewMode}
            options={viewModeSelectOptions}
            onChange={(event) => setViewModeOverride(event.target.value)}
          />
        </div>
      </Modal>

      <Modal
        open={exportFormatOpen}
        title="Export preferences"
        size="sm"
        onClose={() => {
          if (!exportBusy) setExportFormatOpen(false)
        }}
        footer={
          <button
            type="button"
            className="btn"
            disabled={exportBusy}
            onClick={() => setExportFormatOpen(false)}
          >
            Cancel
          </button>
        }
      >
        <p className="preferences-export-format__body">
          <strong>JSON</strong> — full board backup, saved on the server under{' '}
          <code>backup/preferences/</code> and downloaded to this browser.{' '}
          <strong>Excel</strong> — printable snapshot using the filters currently
          set on this page, downloaded to this browser only.
        </p>
        {activeFilterSummary.length > 0 ? (
          <p className="preferences-export-format__summary">
            Active filters: {activeFilterSummary.join(' · ')}
          </p>
        ) : (
          <p className="preferences-export-format__summary">
            No board filters active — Excel exports the full term.
          </p>
        )}
        <div className="preferences-export-format__actions">
          <button
            type="button"
            className="btn btn--primary"
            disabled={exportBusy}
            onClick={() => {
              void handleDownloadBoard()
            }}
          >
            {exportBusy ? 'Exporting…' : 'Export JSON'}
          </button>
          <button
            type="button"
            className="btn"
            disabled={exportBusy}
            onClick={() => {
              void handleDownloadOfferingsExcel()
            }}
          >
            {exportBusy ? 'Exporting…' : 'Export Excel'}
          </button>
        </div>
      </Modal>

      <ConfirmDialog
        open={unassignConfirm != null}
        title={
          unassignConfirm?.offeringIds == null
            ? 'Unassign all Pref 1 & 2?'
            : 'Unassign preferences?'
        }
        message={
          unassignConfirm == null
            ? ''
            : unassignConfirm.offeringIds == null
              ? `Clear Pref 1 and Pref 2 for every offering in ${currentTermName}? Faculty will be unassigned but courses stay on the board.`
              : `Clear ${[
                  unassignConfirm.clearPref1 ? 'Pref 1' : null,
                  unassignConfirm.clearPref2 ? 'Pref 2' : null,
                ]
                  .filter(Boolean)
                  .join(' & ')} on ${unassignConfirm.offeringIds.length} selected offering${
                  unassignConfirm.offeringIds.length === 1 ? '' : 's'
                }? Courses stay on the board.`
        }
        confirmLabel="Unassign"
        danger
        busy={unassignPreferences.isPending}
        onConfirm={() => {
          void handleUnassignConfirm()
        }}
        onCancel={() => {
          if (!unassignPreferences.isPending) setUnassignConfirm(null)
        }}
      />
      <ConfirmDialog
        open={importPendingFile != null}
        title="Replace Preferences board?"
        message={
          importPendingFile
            ? `Import "${importPendingFile.name}" into the selected term? This deletes the current term board and recreates it from the file (replace mode). Courses and faculty must already exist on this server.`
            : ''
        }
        confirmLabel="Import and replace"
        danger
        busy={importBusy}
        onConfirm={() => {
          void handleImportConfirm()
        }}
        onCancel={() => {
          if (!importBusy) setImportPendingFile(null)
        }}
      />

      {effectiveTermId != null ? (
        <CopyFromTermDialog
          open={copyDialogOpen && copySourceTermId == null}
          busy={copyBoard.isPending}
          currentTermId={effectiveTermId}
          currentTermName={currentTermName}
          terms={terms}
          onClose={() => {
            if (!copyBoard.isPending) setCopyDialogOpen(false)
          }}
          onSubmit={(sourceId) => {
            setCopySourceTermId(sourceId)
          }}
        />
      ) : null}

      <ConfirmDialog
        open={copySourceTermId != null}
        title={
          currentOfferingCount > 0
            ? 'Replace Preferences board?'
            : 'Copy Preferences board?'
        }
        message={
          copySourceTermId != null
            ? currentOfferingCount > 0
              ? `Replace all offerings on ${currentTermName} with a copy from ${copySourceTermName}? The source term is left unchanged.`
              : `Copy all offerings from ${copySourceTermName} into empty ${currentTermName}? The source term is left unchanged.`
            : ''
        }
        confirmLabel={currentOfferingCount > 0 ? 'Replace with copy' : 'Copy offerings'}
        danger={currentOfferingCount > 0}
        busy={copyBoard.isPending}
        onConfirm={() => {
          void handleCopyConfirm()
        }}
        onCancel={() => {
          if (!copyBoard.isPending) setCopySourceTermId(null)
        }}
      />
    </section>
  )
}

type PreferenceBoardProps = {
  termId: number
  groups: PreferenceBoardGroup[]
  allGroups: PreferenceBoardGroup[]
  noteOptions: string[]
  assigneeOptions: PreferenceAssigneeOption[]
  sections: Section[]
  selectedIds: Set<number>
  savingIds: Set<number>
  onToggleRow: (id: number, selected: boolean) => void
  onToggleGroup: (rowIds: number[], selected: boolean) => void
  onRemoveSelected: (ids: number[]) => void
  onEditSelected: (ids: number[]) => void
  onUnassignSelected: (
    ids: number[],
    clearPref1: boolean,
    clearPref2: boolean,
  ) => void
  busy: boolean
  onSave: (id: number, payload: PreferenceBoardRowUpdate) => Promise<void>
  onAdd: (group: PreferenceBoardGroup) => void
  onRequestAdd: () => void
  onReorder: (
    batchId: number | null,
    orderedIds: number[],
    offeringGroup?: OfferingGroup | null,
  ) => Promise<void>
}

type LoadReviewState = {
  review: TeachingLoadReview
}

function PreferenceBoard({
  groups,
  allGroups,
  noteOptions,
  assigneeOptions,
  sections,
  selectedIds,
  savingIds,
  onToggleRow,
  onToggleGroup,
  onRemoveSelected,
  onEditSelected,
  onUnassignSelected,
  busy,
  onSave,
  onAdd,
  onRequestAdd,
  onReorder,
}: PreferenceBoardProps) {
  const [loadReview, setLoadReview] = useState<LoadReviewState | null>(null)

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

  const sectionSelectOptions = useMemo(
    () =>
      sections.map((section) => ({
        value: String(section.id),
        label: section.code,
      })),
    [sections],
  )

  const noteSelectOptions = useMemo(
    () => [
      { value: '', label: '—' },
      ...noteOptions.map((note) => ({ value: note, label: note })),
    ],
    [noteOptions],
  )

  const openLoadReview = useCallback(
    (row: PreferenceBoardRow, status: PreferenceLoadStatus) => {
      setLoadReview((current) => {
        if (
          current &&
          current.review.assigneeId === status.assignee_id &&
          current.review.focusOfferingId === row.id
        ) {
          return null
        }
        const review = buildTeachingLoadReview({
          groups: allGroups,
          assigneeOptions,
          status,
          focusOfferingId: row.id,
        })
        if (!review) {
          return current
        }
        return { review }
      })
    },
    [allGroups, assigneeOptions],
  )

  const closeLoadReview = useCallback(() => {
    setLoadReview(null)
  }, [])

  const termBoardEmpty =
    allGroups.length === 0 ||
    allGroups.every((group) => group.rows.length === 0)

  if (termBoardEmpty) {
    return (
      <EmptyState
        title="No offerings yet"
        description="This term has no preference offerings yet. Batches, programs, and sections come from Catalog (shared across terms). Use Add course to choose Regular, Repeat, MS (CS), or MS (DS). Or Copy from term… / Import a JSON export."
        action={
          <button
            type="button"
            className="btn btn--primary"
            disabled={busy}
            onClick={onRequestAdd}
          >
            Add course
          </button>
        }
      />
    )
  }

  if (groups.length === 0) {
    return (
      <EmptyState
        title="No matching batches"
        description="No batch group matches the current filters. Try widening the batch year or program filter."
      />
    )
  }

  return (
    <div className="preferences-board">
      {groups.map((group) => (
        <BatchGroupTable
          key={`${group.offering_group}-${group.batch_label}`}
          group={group}
          assigneeSelectOptions={assigneeSelectOptions}
          sectionSelectOptions={sectionSelectOptions}
          noteSelectOptions={noteSelectOptions}
          selectedIds={selectedIds}
          savingIds={savingIds}
          onToggleRow={onToggleRow}
          onToggleGroup={onToggleGroup}
          onRemoveSelected={onRemoveSelected}
          onEditSelected={onEditSelected}
          onUnassignSelected={onUnassignSelected}
          busy={busy}
          onSave={onSave}
          onAdd={onAdd}
          onReorder={onReorder}
          onOpenLoadReview={openLoadReview}
        />
      ))}
      {loadReview ? (
        <TeachingLoadPopover
          review={loadReview.review}
          onClose={closeLoadReview}
        />
      ) : null}
    </div>
  )
}

type BatchGroupTableProps = {
  group: PreferenceBoardGroup
  assigneeSelectOptions: {
    value: string
    label: string
    departmentCode: string | null
  }[]
  sectionSelectOptions: { value: string; label: string }[]
  noteSelectOptions: { value: string; label: string }[]
  selectedIds: Set<number>
  savingIds: Set<number>
  onToggleRow: (id: number, selected: boolean) => void
  onToggleGroup: (rowIds: number[], selected: boolean) => void
  onRemoveSelected: (ids: number[]) => void
  onEditSelected: (ids: number[]) => void
  onUnassignSelected: PreferenceBoardProps['onUnassignSelected']
  busy: boolean
  onSave: PreferenceBoardProps['onSave']
  onAdd: PreferenceBoardProps['onAdd']
  onReorder: PreferenceBoardProps['onReorder']
  onOpenLoadReview: (row: PreferenceBoardRow, status: PreferenceLoadStatus) => void
}

function BatchGroupTable({
  group,
  assigneeSelectOptions,
  sectionSelectOptions,
  noteSelectOptions,
  selectedIds,
  savingIds,
  onToggleRow,
  onToggleGroup,
  onRemoveSelected,
  onEditSelected,
  onUnassignSelected,
  busy,
  onSave,
  onAdd,
  onReorder,
  onOpenLoadReview,
}: BatchGroupTableProps) {
  const [rows, setRows] = useState(group.rows)
  const [dragId, setDragId] = useState<number | null>(null)
  const [overId, setOverId] = useState<number | null>(null)
  const rowsRef = useRef(rows)
  const dragIdRef = useRef(dragId)
  rowsRef.current = rows
  dragIdRef.current = dragId

  useEffect(() => {
    setRows(group.rows)
  }, [group.rows])

  const persistOrder = useCallback(
    async (nextRows: PreferenceBoardRow[]) => {
      setRows(nextRows)
      await onReorder(
        group.batch_id,
        nextRows.map((row) => row.id),
        group.offering_group,
      )
    },
    [group.batch_id, group.offering_group, onReorder],
  )

  const handleDragStart = useCallback((id: number) => {
    setDragId(id)
  }, [])

  const handleDragOver = useCallback((id: number) => {
    if (dragIdRef.current != null && dragIdRef.current !== id) {
      setOverId(id)
    }
  }, [])

  const handleDrop = useCallback(
    (toId: number) => {
      const fromId = dragIdRef.current
      setDragId(null)
      setOverId(null)
      if (fromId == null || fromId === toId) {
        return
      }
      const currentRows = rowsRef.current
      const fromIndex = currentRows.findIndex((row) => row.id === fromId)
      const toIndex = currentRows.findIndex((row) => row.id === toId)
      if (fromIndex < 0 || toIndex < 0) {
        return
      }
      const next = [...currentRows]
      const [moved] = next.splice(fromIndex, 1)
      next.splice(toIndex, 0, moved)
      void persistOrder(next)
    },
    [persistOrder],
  )

  const handleDragEnd = useCallback(() => {
    setDragId(null)
    setOverId(null)
  }, [])

  const rowIds = useMemo(() => rows.map((row) => row.id), [rows])
  const selectedInGroup = useMemo(
    () => rowIds.filter((id) => selectedIds.has(id)),
    [rowIds, selectedIds],
  )
  const allSelected = rowIds.length > 0 && selectedInGroup.length === rowIds.length
  const someSelected = selectedInGroup.length > 0 && !allSelected
  const isRepeatGroup = group.offering_group === 'repeat'
  const isMsCsGroup =
    group.offering_group === 'ms_cs' || group.offering_group === 'graduate'
  const isMsDsGroup = group.offering_group === 'ms_ds'
  const isMsGroup = isMsCsGroup || isMsDsGroup
  const groupModifier = isRepeatGroup
    ? 'repeat'
    : isMsDsGroup
      ? 'ms-ds'
      : isMsCsGroup
        ? 'ms-cs'
        : departmentBadgeModifier(group.program_code)

  return (
    <section
      className={`preferences-board__group surface preferences-board__group--${groupModifier}`}
    >
      <header className="preferences-board__group-head">
        <div className="preferences-board__group-title">
          <h3>{group.batch_label}</h3>
          {group.program_code ? (
            <DepartmentBadge code={group.program_code} />
          ) : null}
          <span>
            {rows.length} course{rows.length === 1 ? '' : 's'}
            {selectedInGroup.length > 0
              ? ` · ${selectedInGroup.length} selected`
              : ''}
          </span>
        </div>
        <div className="preferences-board__group-actions">
          {selectedInGroup.length > 0 ? (
            <>
              <button
                type="button"
                className="btn"
                disabled={busy}
                onClick={() => onToggleGroup(selectedInGroup, false)}
              >
                Clear
              </button>
              <button
                type="button"
                className="btn"
                disabled={busy}
                onClick={() => onUnassignSelected(selectedInGroup, true, false)}
              >
                Unassign Pref 1
              </button>
              <button
                type="button"
                className="btn"
                disabled={busy}
                onClick={() => onUnassignSelected(selectedInGroup, false, true)}
              >
                Unassign Pref 2
              </button>
              <button
                type="button"
                className="btn"
                disabled={busy}
                onClick={() => onUnassignSelected(selectedInGroup, true, true)}
              >
                Unassign both
              </button>
              {selectedInGroup.length === 1 ? (
                <button
                  type="button"
                  className="btn"
                  disabled={busy}
                  onClick={() => onEditSelected(selectedInGroup)}
                >
                  Edit selected
                </button>
              ) : null}
              <button
                type="button"
                className="btn btn--danger"
                disabled={busy}
                onClick={() => onRemoveSelected(selectedInGroup)}
              >
                Remove selected ({selectedInGroup.length})
              </button>
            </>
          ) : null}
          <button
            type="button"
            className="btn btn--primary"
            disabled={
              busy ||
              (!isRepeatGroup && !isMsGroup && group.batch_id == null)
            }
            onClick={() => onAdd(group)}
          >
            {isMsDsGroup
              ? 'Add MS (DS)'
              : isMsCsGroup
                ? 'Add MS (CS)'
                : isRepeatGroup
                  ? 'Add repeat'
                  : 'Add course'}
          </button>
        </div>
      </header>
      <div className="preferences-board__table-wrap">
        <table className="preferences-board__table">
          <colgroup>
            <col className="preferences-board__col preferences-board__col--select" />
            <col className="preferences-board__col preferences-board__col--drag" />
            <col className="preferences-board__col preferences-board__col--code" />
            <col className="preferences-board__col preferences-board__col--name" />
            {isRepeatGroup ? (
              <col className="preferences-board__col preferences-board__col--batch" />
            ) : null}
            <col className="preferences-board__col preferences-board__col--section" />
            <col className="preferences-board__col preferences-board__col--note" />
            <col className="preferences-board__col preferences-board__col--cr" />
            <col className="preferences-board__col preferences-board__col--students" />
            <col className="preferences-board__col preferences-board__col--pref" />
            <col className="preferences-board__col preferences-board__col--pref" />
            <col className="preferences-board__col preferences-board__col--comment" />
          </colgroup>
          <thead>
            <tr>
              <th>
                <input
                  type="checkbox"
                  className="preferences-board__checkbox"
                  checked={allSelected}
                  ref={(element) => {
                    if (element) {
                      element.indeterminate = someSelected
                    }
                  }}
                  disabled={busy || rowIds.length === 0}
                  aria-label={`Select all courses in ${group.batch_label}`}
                  onChange={(event) => {
                    onToggleGroup(rowIds, event.target.checked)
                  }}
                />
              </th>
              <th aria-label="Reorder" />
              <th>Code</th>
              <th>Name</th>
              {isRepeatGroup ? <th>For batch</th> : null}
              <th>Section</th>
              <th>Type</th>
              <th>Cr.</th>
              <th>Students</th>
              <th>Preference 1</th>
              <th>Preference 2</th>
              <th>Comment</th>
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td
                  colSpan={isRepeatGroup ? 12 : 11}
                  className="preferences-board__empty-row"
                >
                  {isMsDsGroup
                    ? 'No MS (DS) courses yet. Use Add MS (DS) to offer a Data Science graduate course.'
                    : isMsCsGroup
                      ? 'No MS (CS) courses yet. Use Add MS (CS) to offer a Computer Science graduate course.'
                      : isRepeatGroup
                        ? 'No repeated courses or labs yet. Use Add repeat to offer a course for a chosen batch.'
                        : 'No courses in this batch yet.'}
                </td>
              </tr>
            ) : (
              rows.map((row) => (
                <PreferenceRowEditor
                  key={row.id}
                  row={row}
                  showBatch={isRepeatGroup}
                  selected={selectedIds.has(row.id)}
                  onToggleRow={onToggleRow}
                  assigneeOptions={assigneeSelectOptions}
                  sectionOptions={sectionSelectOptions}
                  noteOptions={noteSelectOptions}
                  busy={busy || savingIds.has(row.id)}
                  dragging={dragId === row.id}
                  dropTarget={overId === row.id && dragId !== row.id}
                  onSave={onSave}
                  onDragStartRow={handleDragStart}
                  onDragOverRow={handleDragOver}
                  onDropRow={handleDrop}
                  onDragEnd={handleDragEnd}
                  onOpenLoadReview={onOpenLoadReview}
                />
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}

type PreferenceRowEditorProps = {
  row: PreferenceBoardRow
  showBatch?: boolean
  selected: boolean
  onToggleRow: (id: number, selected: boolean) => void
  assigneeOptions: {
    value: string
    label: string
    departmentCode: string | null
  }[]
  sectionOptions: { value: string; label: string }[]
  noteOptions: { value: string; label: string }[]
  busy: boolean
  dragging: boolean
  dropTarget: boolean
  onSave: PreferenceBoardProps['onSave']
  onDragStartRow: (id: number) => void
  onDragOverRow: (id: number) => void
  onDropRow: (id: number) => void
  onDragEnd: () => void
  onOpenLoadReview: BatchGroupTableProps['onOpenLoadReview']
}

const PreferenceRowEditor = memo(function PreferenceRowEditor({
  row,
  showBatch = false,
  selected,
  onToggleRow,
  assigneeOptions,
  sectionOptions,
  noteOptions,
  busy,
  dragging,
  dropTarget,
  onSave,
  onDragStartRow,
  onDragOverRow,
  onDropRow,
  onDragEnd,
  onOpenLoadReview,
}: PreferenceRowEditorProps) {
  return (
    <tr
      className={[
        dragging ? 'preferences-board__row--dragging' : '',
        dropTarget ? 'preferences-board__row--drop-target' : '',
        selected ? 'preferences-board__row--selected' : '',
      ]
        .filter(Boolean)
        .join(' ')}
      onDragOver={(event) => {
        event.preventDefault()
        onDragOverRow(row.id)
      }}
      onDrop={(event) => {
        event.preventDefault()
        onDropRow(row.id)
      }}
    >
      <td className="preferences-board__select-cell">
        <input
          type="checkbox"
          className="preferences-board__checkbox"
          checked={selected}
          disabled={busy}
          aria-label={`Select ${row.course_code}`}
          onChange={(event) => onToggleRow(row.id, event.target.checked)}
        />
      </td>
      <PreferenceRowFields
        row={row}
        showBatch={showBatch}
        assigneeOptions={assigneeOptions}
        sectionOptions={sectionOptions}
        noteOptions={noteOptions}
        busy={busy}
        onSave={onSave}
        onDragStartRow={onDragStartRow}
        onDragEnd={onDragEnd}
        onOpenLoadReview={onOpenLoadReview}
      />
    </tr>
  )
})

type PreferenceRowFieldsProps = {
  row: PreferenceBoardRow
  showBatch?: boolean
  assigneeOptions: PreferenceRowEditorProps['assigneeOptions']
  sectionOptions: PreferenceRowEditorProps['sectionOptions']
  noteOptions: PreferenceRowEditorProps['noteOptions']
  busy: boolean
  onSave: PreferenceBoardProps['onSave']
  onDragStartRow: (id: number) => void
  onDragEnd: () => void
  onOpenLoadReview: BatchGroupTableProps['onOpenLoadReview']
}

const PreferenceRowFields = memo(function PreferenceRowFields({
  row,
  showBatch = false,
  assigneeOptions,
  sectionOptions,
  noteOptions,
  busy,
  onSave,
  onDragStartRow,
  onDragEnd,
  onOpenLoadReview,
}: PreferenceRowFieldsProps) {
  const [sectionId, setSectionId] = useState(String(row.section_id))
  const [note, setNote] = useState(row.note ?? '')
  const [students, setStudents] = useState(
    row.expected_students != null ? String(row.expected_students) : '',
  )
  const [pref1, setPref1] = useState(
    row.pref1_assignee_id != null ? String(row.pref1_assignee_id) : '',
  )
  const [pref2, setPref2] = useState(
    row.pref2_assignee_id != null ? String(row.pref2_assignee_id) : '',
  )
  const { pushToast } = useToast()

  useEffect(() => {
    setSectionId(String(row.section_id))
    setNote(row.note ?? '')
    setStudents(row.expected_students != null ? String(row.expected_students) : '')
    setPref1(row.pref1_assignee_id != null ? String(row.pref1_assignee_id) : '')
    setPref2(row.pref2_assignee_id != null ? String(row.pref2_assignee_id) : '')
  }, [
    row.section_id,
    row.note,
    row.expected_students,
    row.pref1_assignee_id,
    row.pref2_assignee_id,
  ])

  async function persist(next: {
    sectionId?: string
    note?: string
    students?: string
    pref1?: string
    pref2?: string
  }) {
    const sec = next.sectionId ?? sectionId
    const n = next.note ?? note
    const s = next.students ?? students
    const p1 = next.pref1 ?? pref1
    const p2 = next.pref2 ?? pref2

    const payload: PreferenceBoardRowUpdate = {
      note: n.trim() === '' ? undefined : n,
      clear_note: n.trim() === '',
      pref1_assignee_id: p1 ? Number(p1) : undefined,
      clear_pref1: !p1,
      pref2_assignee_id: p2 ? Number(p2) : undefined,
      clear_pref2: !p2,
    }
    if (next.students !== undefined) {
      const parsedStudents = parseExpectedStudents(s)
      if (!parsedStudents.ok) {
        setStudents(
          row.expected_students != null ? String(row.expected_students) : '',
        )
        pushToast({
          tone: 'danger',
          title: 'Invalid student count',
          description: INVALID_STUDENT_COUNT_MESSAGE,
        })
        return
      }
      payload.expected_students = parsedStudents.value ?? undefined
      payload.clear_expected_students = parsedStudents.value === null
    }
    if (sec) {
      payload.section_id = Number(sec)
    }
    await onSave(row.id, payload)
  }

  return (
    <>
      <td className="preferences-board__drag">
        <button
          type="button"
          className="preferences-board__drag-handle"
          draggable={!busy}
          title="Drag to reorder"
          aria-label={`Drag to reorder ${row.course_code}`}
          disabled={busy}
          onDragStart={(event) => {
            event.dataTransfer.effectAllowed = 'move'
            event.dataTransfer.setData('text/plain', String(row.id))
            onDragStartRow(row.id)
          }}
          onDragEnd={onDragEnd}
        >
          ⋮⋮
        </button>
      </td>
      <td className="preferences-board__code">{row.course_code}</td>
      <td>{row.course_name}</td>
      {showBatch ? (
        <td className="preferences-board__batch-cell">
          <span className="preferences-board__batch-label">
            {row.batch_label ?? '—'}
          </span>
        </td>
      ) : null}
      <td>
        <select
          className="preferences-board__select preferences-board__select--section"
          value={sectionId}
          disabled={busy}
          onChange={(event) => {
            const value = event.target.value
            setSectionId(value)
            void persist({ sectionId: value })
          }}
        >
          {sectionOptions.map((option) => (
            <option key={`sec-${row.id}-${option.value}`} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </td>
      <td>
        <select
          className="preferences-board__select preferences-board__select--note"
          value={note}
          disabled={busy}
          onChange={(event) => {
            const value = event.target.value
            setNote(value)
            void persist({ note: value })
          }}
        >
          {noteOptions.map((option) => (
            <option key={`note-${row.id}-${option.value || 'none'}`} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
      </td>
      <td>{row.credit_hours ?? '—'}</td>
      <td>
        <input
          className="preferences-board__input"
          type="number"
          min={0}
          value={students}
          disabled={busy}
          onChange={(event) => setStudents(event.target.value)}
          onBlur={() => {
            void persist({ students })
          }}
        />
      </td>
      <td>
        <AssigneeCombobox
          compact
          aria-label={`Preference 1 for ${row.course_code}`}
          value={pref1}
          options={assigneeOptions}
          disabled={busy}
          onChange={(next) => {
            setPref1(next)
            void persist({ pref1: next })
          }}
        />
      </td>
      <td>
        <AssigneeCombobox
          compact
          aria-label={`Preference 2 for ${row.course_code}`}
          value={pref2}
          options={assigneeOptions}
          disabled={busy}
          onChange={(next) => {
            setPref2(next)
            void persist({ pref2: next })
          }}
        />
      </td>
      <td className="preferences-board__comment-cell">
        <div className="preferences-board__comment">
          <LoadStatusBadge
            status={row.load_status}
            onOpen={(status) => onOpenLoadReview(row, status)}
          />
        </div>
      </td>
    </>
  )
})

function LoadStatusBadge({
  status,
  onOpen,
}: {
  status: PreferenceLoadStatus | null
  onOpen: (status: PreferenceLoadStatus) => void
}) {
  if (!status || status.level === 'ok' || !status.message) {
    return null
  }

  const canReview = status.assignee_id != null && status.max_courses != null

  if (!canReview) {
    return (
      <span
        className={`preferences-board__status preferences-board__status--${status.level}`}
      >
        <span className="preferences-board__status-arrow" aria-hidden="true">
          →
        </span>
        {status.message}
      </span>
    )
  }

  return (
    <button
      type="button"
      className={`preferences-board__status preferences-board__status--button preferences-board__status--${status.level}`}
      title="Review teaching load"
      aria-label={`${status.message}. Review teaching load.`}
      onClick={() => {
        onOpen(status)
      }}
    >
      <span className="preferences-board__status-arrow" aria-hidden="true">
        →
      </span>
      {status.message}
    </button>
  )
}
