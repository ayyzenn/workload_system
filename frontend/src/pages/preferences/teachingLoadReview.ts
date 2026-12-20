import type {
  PreferenceAssigneeOption,
  PreferenceBoardGroup,
  PreferenceLoadStatus,
  PreferenceLoadStatusLevel,
} from '@/services'

export type TeachingLoadReviewItem = {
  offeringId: number
  courseCode: string
  courseName: string
  batchLabel: string | null
  sectionCode: string
  preferenceRank: number
  ordinal: number
  level: PreferenceLoadStatusLevel
}

export type TeachingLoadReview = {
  assigneeId: number
  facultyName: string
  maxCourses: number
  focusOfferingId: number
  focusOrdinal: number
  focusLevel: PreferenceLoadStatusLevel
  items: TeachingLoadReviewItem[]
}

function countsTowardLoad(
  rankCode: string | null | undefined,
  preferenceRank: number,
): boolean {
  if (rankCode === 'hod' || rankCode === 'director') {
    return preferenceRank === 1 || preferenceRank === 2
  }
  return preferenceRank === 1
}

/**
 * Build a term teaching-load review from the full (unfiltered) preference board.
 * Row levels come from server load_status when it belongs to this assignee, so
 * only overload slots show visiting/error — matching ordinal badge rules.
 */
export function buildTeachingLoadReview(args: {
  groups: PreferenceBoardGroup[]
  assigneeOptions: PreferenceAssigneeOption[]
  status: PreferenceLoadStatus
  focusOfferingId: number
}): TeachingLoadReview | null {
  const assigneeId = args.status.assignee_id
  const maxCourses = args.status.max_courses
  if (assigneeId == null || maxCourses == null || maxCourses < 1) {
    return null
  }

  const option = args.assigneeOptions.find((item) => item.id === assigneeId)
  const rankCode = args.status.rank_code ?? option?.rank_code ?? null
  const facultyName = option?.label ?? 'Faculty'
  const items: TeachingLoadReviewItem[] = []
  let ordinal = 0

  for (const group of args.groups) {
    for (const row of group.rows) {
      const slots: { rank: number; id: number | null }[] = [
        { rank: 1, id: row.pref1_assignee_id },
        { rank: 2, id: row.pref2_assignee_id },
      ]
      for (const slot of slots) {
        if (slot.id !== assigneeId || !countsTowardLoad(rankCode, slot.rank)) {
          continue
        }
        ordinal += 1
        const ownStatus =
          row.load_status?.assignee_id === assigneeId ? row.load_status : null
        items.push({
          offeringId: row.id,
          courseCode: row.course_code,
          courseName: row.course_name,
          batchLabel: row.batch_label ?? group.batch_label,
          sectionCode: row.section_code,
          preferenceRank: slot.rank,
          ordinal: ownStatus?.count ?? ordinal,
          level: ownStatus?.level ?? 'ok',
        })
      }
    }
  }

  const focus =
    items.find((item) => item.offeringId === args.focusOfferingId) ??
    items.find((item) => item.ordinal === args.status.count)

  return {
    assigneeId,
    facultyName,
    maxCourses,
    focusOfferingId: focus?.offeringId ?? args.focusOfferingId,
    focusOrdinal: focus?.ordinal ?? args.status.count,
    focusLevel: focus?.level ?? args.status.level,
    items,
  }
}

export function teachingLoadSummary(review: TeachingLoadReview): string {
  const { maxCourses, focusOrdinal, focusLevel } = review
  if (focusLevel === 'visiting') {
    return `Max ${maxCourses} courses; this assignment is visiting (course ${focusOrdinal}).`
  }
  if (focusLevel === 'error') {
    return `Max ${maxCourses} courses; this assignment exceeds the visiting slot (course ${focusOrdinal}).`
  }
  return `Max ${maxCourses} courses; this assignment is within limit (course ${focusOrdinal}).`
}

export function loadLevelLabel(level: PreferenceLoadStatusLevel): string {
  if (level === 'visiting') {
    return 'Visiting'
  }
  if (level === 'error') {
    return 'Over limit'
  }
  return 'Within limit'
}
