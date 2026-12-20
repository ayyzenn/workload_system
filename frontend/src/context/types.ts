export type ThemeMode = 'light' | 'dark'

export const THEME_STORAGE_KEY = 'fwms-theme'

/** Homepage-selected default term used across Preferences, Workload, etc. */
export const WORKING_TERM_STORAGE_KEY = 'fwms-working-term-id'

/** Sidebar pinned preference shared across same-origin tabs. */
export const SIDEBAR_PINNED_STORAGE_KEY = 'fwms.sidebarPinned'

/** Per-tab UI admin gate (sessionStorage; cleared when the tab closes). */
export const ADMIN_SESSION_STORAGE_KEY = 'fwms-admin-session'
