import { useTheme } from '@/context/ThemeProvider'
import './ThemeSwitch.css'

function MoonIcon() {
  return (
    <svg
      className="theme-switch__glyph"
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M20.5 14.2A8.2 8.2 0 0 1 9.8 3.5 8.5 8.5 0 1 0 20.5 14.2z" />
    </svg>
  )
}

function SunIcon() {
  return (
    <svg
      className="theme-switch__glyph"
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2.5v2.2M12 19.3v2.2M4.9 4.9l1.6 1.6M17.5 17.5l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.9 19.1l1.6-1.6M17.5 6.5l1.6-1.6" />
    </svg>
  )
}

export function ThemeSwitch() {
  const { theme, toggleTheme } = useTheme()
  const next = theme === 'light' ? 'dark' : 'light'
  const isDark = theme === 'dark'

  return (
    <button
      type="button"
      className="theme-switch"
      onClick={toggleTheme}
      aria-label={`Switch to ${next} mode`}
      aria-pressed={isDark}
      title={`Switch to ${next} mode`}
    >
      <span className="theme-switch__icon" aria-hidden="true">
        {theme === 'light' ? <MoonIcon /> : <SunIcon />}
      </span>
      <span className="theme-switch__label">
        {theme === 'light' ? 'Dark' : 'Light'}
      </span>
    </button>
  )
}
