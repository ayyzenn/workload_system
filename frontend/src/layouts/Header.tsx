import type { RefObject } from 'react'
import { useNavigate } from 'react-router-dom'
import { ThemeSwitch } from '@/components/ThemeSwitch'
import { useAdminAuth } from '@/context/AdminAuthProvider'
import './Header.css'

type HeaderProps = {
  title: string
  onMenuClick: () => void
  menuExpanded: boolean
  menuControlsId: string
  menuButtonRef?: RefObject<HTMLButtonElement | null>
}

export function Header({
  title,
  onMenuClick,
  menuExpanded,
  menuControlsId,
  menuButtonRef,
}: HeaderProps) {
  const { logout } = useAdminAuth()
  const navigate = useNavigate()

  function handleLogout() {
    logout()
    void navigate('/login', { replace: true })
  }

  return (
    <header className="header">
      <div className="header__left">
        <button
          ref={menuButtonRef}
          type="button"
          className="btn btn--icon header__menu"
          onClick={onMenuClick}
          aria-label={menuExpanded ? 'Close navigation' : 'Open navigation'}
          aria-expanded={menuExpanded}
          aria-controls={menuControlsId}
        >
          <span aria-hidden="true">☰</span>
        </button>
      </div>

      <h1 className="header__title">{title}</h1>

      <div className="header__right">
        <button
          type="button"
          className="btn btn--muted header__logout"
          onClick={handleLogout}
        >
          Sign out
        </button>
        <ThemeSwitch />
      </div>
    </header>
  )
}
