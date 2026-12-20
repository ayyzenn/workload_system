/**
 * Faculty designation / rank ordering helpers.
 * Display names and codes match backend `faculty_ranks` / Excel normalize.
 */

import { catalogCodeSortRank, normalizeCatalogCode } from '@/utils/catalogOrder'

export type FacultyRankCode =
  | 'hod'
  | 'director'
  | 'professor'
  | 'assoc_prof'
  | 'asst_prof'
  | 'lecturer'
  | 'lab_instructor'
  | 'fyp_coordinator'
  | 'visiting'
  | 'other'

/** Canonical single-department order: HOD → Director → Professor → … */
const SINGLE_DEPT_RANK: Record<FacultyRankCode, number> = {
  hod: 1,
  director: 5,
  professor: 10,
  assoc_prof: 20,
  asst_prof: 30,
  lecturer: 40,
  lab_instructor: 50,
  fyp_coordinator: 60,
  visiting: 70,
  other: 90,
}

/**
 * Map free-text designation (or rank code) to a faculty_ranks.code.
 * Mirrors backend `map_rank_code` so Excel / DB labels stay aligned.
 */
export function mapDesignationToRankCode(
  designation: string | null | undefined,
): FacultyRankCode {
  if (!designation) {
    return 'other'
  }
  const d = designation.trim().toLowerCase()
  if (!d) {
    return 'other'
  }
  if (
    d === 'hod' ||
    d === 'director' ||
    d === 'professor' ||
    d === 'lecturer' ||
    d === 'visiting' ||
    d === 'other'
  ) {
    return d
  }
  if (d === 'assoc_prof' || d === 'asst_prof' || d === 'lab_instructor' || d === 'fyp_coordinator') {
    return d
  }
  if (d.includes('lab instructor') || d.includes('lab_instructor')) {
    return 'lab_instructor'
  }
  if (d.includes('visiting')) {
    return 'visiting'
  }
  if (d.includes('fyp')) {
    return 'fyp_coordinator'
  }
  if (d.includes('hod') || d.includes('head of department') || d.includes('head of the department')) {
    return 'hod'
  }
  if (d.includes('director')) {
    return 'director'
  }
  if (d.includes('lecturer')) {
    return 'lecturer'
  }
  if (d.includes('assoc')) {
    return 'assoc_prof'
  }
  if (d.includes('asst') || d.includes('assistant')) {
    return 'asst_prof'
  }
  if (d.includes('professor')) {
    return 'professor'
  }
  return 'other'
}

export function designationSortRank(designation: string | null | undefined): number {
  return SINGLE_DEPT_RANK[mapDesignationToRankCode(designation)] ?? SINGLE_DEPT_RANK.other
}

/**
 * All-departments Workload ladder (CS HOD pulled before Directors / other HODs):
 * 0 CS HOD → 1 Directors → 2 other HODs → 3 Professors → 4 Assoc →
 * 5 Asst → 6 Lecturers → 7 Lab instructors → 8 FYP → 9 Visiting → 10 other
 */
export function allDepartmentsDesignationBucket(
  designation: string | null | undefined,
  departmentCode: string | null | undefined,
): number {
  const rank = mapDesignationToRankCode(designation)
  const isCs = normalizeCatalogCode(departmentCode) === 'CS'

  if (rank === 'hod' && isCs) {
    return 0
  }
  if (rank === 'director') {
    return 1
  }
  if (rank === 'hod') {
    return 2
  }
  if (rank === 'professor') {
    return 3
  }
  if (rank === 'assoc_prof') {
    return 4
  }
  if (rank === 'asst_prof') {
    return 5
  }
  if (rank === 'lecturer') {
    return 6
  }
  if (rank === 'lab_instructor') {
    return 7
  }
  if (rank === 'fyp_coordinator') {
    return 8
  }
  if (rank === 'visiting') {
    return 9
  }
  return 10
}

export type WorkloadSortablePerson = {
  designation: string | null | undefined
  department_code: string | null | undefined
  name?: string | null
}

/**
 * Compare for All-departments view:
 * 1) designation/leadership ladder (CS HOD first)
 * 2) department catalog order (CS on top)
 * 3) stable original index, then name
 */
export function compareWorkloadPeopleAllDepartments(
  a: WorkloadSortablePerson,
  b: WorkloadSortablePerson,
  indexA = 0,
  indexB = 0,
): number {
  const bucketDiff =
    allDepartmentsDesignationBucket(a.designation, a.department_code) -
    allDepartmentsDesignationBucket(b.designation, b.department_code)
  if (bucketDiff !== 0) {
    return bucketDiff
  }

  const deptDiff =
    catalogCodeSortRank(a.department_code) - catalogCodeSortRank(b.department_code)
  if (deptDiff !== 0) {
    return deptDiff
  }

  if (indexA !== indexB) {
    return indexA - indexB
  }

  return (a.name ?? '').localeCompare(b.name ?? '', undefined, { sensitivity: 'base' })
}
