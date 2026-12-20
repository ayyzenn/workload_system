import { useEffect, useId, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { SIDEBAR_PINNED_STORAGE_KEY } from '@/context/types'
import { Header } from '@/layouts/Header'
import { Sidebar } from '@/layouts/Sidebar'
import { NAV_ITEMS } from '@/routes/nav'
import './AppLayout.css'

function titleFromPath(pathname: string): string {
  const match = NAV_ITEMS.find((item) =>
    item.end ? pathname === item.to : pathname.startsWith(item.to),
  )
  return match?.label ?? 'FWMS'
}

function readPinnedPreference(): boolean {
  const stored = localStorage.getItem(SIDEBAR_PINNED_STORAGE_KEY)
  if (stored === '0' || stored === 'false') {
    return false
  }
  return true
}

export function AppLayout() {
  const location = useLocation()
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [sidebarPinned, setSidebarPinned] = useState(readPinnedPreference)
  const title = titleFromPath(location.pathname)
  const sidebarId = useId()
  const menuButtonRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    setSidebarOpen(false)
  }, [location.pathname])

  useEffect(() => {
    document.title = `${title} · FWMS`
  }, [title])

  useEffect(() => {
    localStorage.setItem(SIDEBAR_PINNED_STORAGE_KEY, sidebarPinned ? '1' : '0')
  }, [sidebarPinned])

  useEffect(() => {
    function onStorage(event: StorageEvent) {
      if (event.key !== SIDEBAR_PINNED_STORAGE_KEY || event.newValue == null) {
        return
      }
      setSidebarPinned(event.newValue !== '0' && event.newValue !== 'false')
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  useEffect(() => {
    if (!sidebarOpen) {
      return
    }

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setSidebarOpen(false)
        menuButtonRef.current?.focus()
      }
    }

    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [sidebarOpen])

  return (
    <div
      className={`app-shell${sidebarPinned ? '' : ' app-shell--sidebar-collapsed'}`}
    >
      <Sidebar
        id={sidebarId}
        open={sidebarOpen}
        pinned={sidebarPinned}
        onTogglePin={() => setSidebarPinned((pinned) => !pinned)}
        onNavigate={() => setSidebarOpen(false)}
      />

      {sidebarOpen ? (
        <button
          type="button"
          className="app-shell__backdrop"
          aria-label="Close navigation"
          onClick={() => setSidebarOpen(false)}
        />
      ) : null}

      <div className="app-shell__main">
        <Header
          title={title}
          menuButtonRef={menuButtonRef}
          menuExpanded={sidebarOpen}
          menuControlsId={sidebarId}
          onMenuClick={() => setSidebarOpen((open) => !open)}
        />
        <main id="main-content" className="app-shell__content" tabIndex={-1}>
          <Outlet />
        </main>
      </div>
    </div>
  )
}
