export type NavGroupId = 'work' | 'directory' | 'system'

export type NavIconId =
  | 'home'
  | 'preferences'
  | 'workload'
  | 'unassigned'
  | 'electives'
  | 'departments'
  | 'teachers'
  | 'batchAdvisors'
  | 'courses'
  | 'catalog'
  | 'audit'
  | 'settings'

export type NavItem = {
  to: string
  label: string
  icon: NavIconId
  group: NavGroupId
  end?: boolean
}

export const NAV_GROUPS: { id: NavGroupId; label: string }[] = [
  { id: 'work', label: 'Work' },
  { id: 'directory', label: 'Directory' },
  { id: 'system', label: 'System' },
]

/** Shell navigation — drives sidebar and feature routes. */
export const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Home', icon: 'home', group: 'work', end: true },
  { to: '/preferences', label: 'Preferences', icon: 'preferences', group: 'work' },
  { to: '/workload', label: 'Workload', icon: 'workload', group: 'work' },
  { to: '/unassigned', label: 'Unassigned', icon: 'unassigned', group: 'work' },
  { to: '/electives', label: 'Electives', icon: 'electives', group: 'work' },
  { to: '/departments', label: 'Departments', icon: 'departments', group: 'directory' },
  { to: '/teachers', label: 'Faculty', icon: 'teachers', group: 'directory' },
  { to: '/batch-advisors', label: 'Batch Advisors', icon: 'batchAdvisors', group: 'directory' },
  { to: '/courses', label: 'Courses', icon: 'courses', group: 'directory' },
  { to: '/catalog', label: 'Catalog', icon: 'catalog', group: 'directory' },
  { to: '/audit', label: 'Audit', icon: 'audit', group: 'system' },
  { to: '/settings', label: 'Settings', icon: 'settings', group: 'system' },
]

/** Non-home nav items used to register feature routes. */
export const FEATURE_NAV_ITEMS = NAV_ITEMS.filter((item) => item.to !== '/')
