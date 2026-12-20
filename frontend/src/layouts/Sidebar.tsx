import { useMemo, useState } from 'react'
import { NavLink } from 'react-router-dom'
import { NAV_GROUPS, NAV_ITEMS, type NavIconId } from '@/routes/nav'
import './Sidebar.css'

type SidebarProps = {
  id: string
  open: boolean
  pinned: boolean
  onTogglePin: () => void
  onNavigate?: () => void
}

function NavIcon({ name }: { name: NavIconId }) {
  const common = {
    width: 18,
    height: 18,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.75,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    'aria-hidden': true as const,
  }

  switch (name) {
    case 'home':
      return (
        <svg {...common}>
          <path d="M4 10.5 12 4l8 6.5V20a1 1 0 0 1-1 1h-5v-6H10v6H5a1 1 0 0 1-1-1v-9.5z" />
        </svg>
      )
    case 'preferences':
      return (
        <svg {...common}>
          <path d="M9 6h11M9 12h11M9 18h11" />
          <circle cx="5" cy="6" r="1.5" fill="currentColor" stroke="none" />
          <circle cx="5" cy="12" r="1.5" fill="currentColor" stroke="none" />
          <circle cx="5" cy="18" r="1.5" fill="currentColor" stroke="none" />
        </svg>
      )
    case 'workload':
      return (
        <svg {...common}>
          <path d="M4 19V5" />
          <path d="M4 19h16" />
          <path d="M8 16V10" />
          <path d="M12 16V7" />
          <path d="M16 16v-4" />
        </svg>
      )
    case 'unassigned':
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="8.25" />
          <path d="M12 8v5" />
          <circle cx="12" cy="16.25" r="1" fill="currentColor" stroke="none" />
        </svg>
      )
    case 'electives':
      return (
        <svg {...common}>
          <path d="M8 4h8a2 2 0 0 1 2 2v14l-6-3-6 3V6a2 2 0 0 1 2-2z" />
          <path d="M10 9h4M10 12h4" />
        </svg>
      )
    case 'departments':
      return (
        <svg {...common}>
          <path d="M3 20h18" />
          <path d="M5 20V8l7-4 7 4v12" />
          <path d="M9 20v-6h6v6" />
        </svg>
      )
    case 'teachers':
      return (
        <svg {...common}>
          <circle cx="12" cy="8" r="3.25" />
          <path d="M5.5 19.5a6.5 6.5 0 0 1 13 0" />
        </svg>
      )
    case 'batchAdvisors':
      return (
        <svg {...common}>
          <circle cx="9" cy="8" r="2.75" />
          <path d="M3.5 19a5.5 5.5 0 0 1 11 0" />
          <path d="M16 8h5" />
          <path d="M18.5 5.5v5" />
          <path d="M15 14.5h6" />
          <path d="M15 17.5h4" />
        </svg>
      )
    case 'courses':
      return (
        <svg {...common}>
          <path d="M4 5.5A1.5 1.5 0 0 1 5.5 4H12v16H5.5A1.5 1.5 0 0 1 4 18.5v-13z" />
          <path d="M12 4h6.5A1.5 1.5 0 0 1 20 5.5v13a1.5 1.5 0 0 1-1.5 1.5H12" />
        </svg>
      )
    case 'catalog':
      return (
        <svg {...common}>
          <rect x="4" y="4" width="16" height="16" rx="2" />
          <path d="M8 9h8M8 12h8M8 15h5" />
        </svg>
      )
    case 'audit':
      return (
        <svg {...common}>
          <path d="M8 7h11M8 12h11M8 17h7" />
          <path d="M5 7h.01M5 12h.01M5 17h.01" />
        </svg>
      )
    case 'settings':
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="3" />
          <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z" />
        </svg>
      )
    default:
      return null
  }
}

function PinIcon({ pinned }: { pinned: boolean }) {
  const common = {
    width: 18,
    height: 18,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.75,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    'aria-hidden': true as const,
  }

  // Pinned → show collapse affordance; unpinned → show expand/pin affordance.
  if (pinned) {
    return (
      <svg {...common}>
        <rect x="3.5" y="4" width="17" height="16" rx="2" />
        <path d="M9.5 4v16" />
        <path d="M14.5 9.5 12 12l2.5 2.5" />
      </svg>
    )
  }

  return (
    <svg {...common}>
      <rect x="3.5" y="4" width="17" height="16" rx="2" />
      <path d="M9.5 4v16" />
      <path d="M12 9.5 14.5 12 12 14.5" />
    </svg>
  )
}

export function Sidebar({
  id,
  open,
  pinned,
  onTogglePin,
  onNavigate,
}: SidebarProps) {
  const [hovered, setHovered] = useState(false)
  const expanded = pinned || hovered

  const grouped = useMemo(
    () =>
      NAV_GROUPS.map((group) => ({
        ...group,
        items: NAV_ITEMS.filter((item) => item.group === group.id),
      })).filter((group) => group.items.length > 0),
    [],
  )

  return (
    <aside
      id={id}
      className={[
        'sidebar',
        open ? 'sidebar--open' : '',
        pinned ? 'sidebar--pinned' : 'sidebar--unpinned',
        expanded ? 'sidebar--expanded' : 'sidebar--collapsed',
      ]
        .filter(Boolean)
        .join(' ')}
      aria-label="Primary"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <div className="sidebar__brand">
        <span className="sidebar__mark" aria-hidden="true">
          FW
        </span>
        <div className="sidebar__titles">
          <strong>FWMS</strong>
          <span>Faculty Workload</span>
        </div>
      </div>

      <nav className="sidebar__nav" aria-label="Sections">
        {grouped.map((group) => (
          <div key={group.id} className="sidebar__group">
            <p className="sidebar__group-label">{group.label}</p>
            <div className="sidebar__group-links">
              {group.items.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  title={item.label}
                  className={({ isActive }) =>
                    `sidebar__link${isActive ? ' sidebar__link--active' : ''}`
                  }
                  onClick={onNavigate}
                >
                  <span className="sidebar__link-icon">
                    <NavIcon name={item.icon} />
                  </span>
                  <span className="sidebar__link-label">{item.label}</span>
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </nav>

      <div className="sidebar__footer">
        <button
          type="button"
          className="sidebar__pin"
          onClick={onTogglePin}
          aria-pressed={pinned}
          aria-label={pinned ? 'Unpin sidebar' : 'Pin sidebar'}
          title={pinned ? 'Unpin sidebar' : 'Pin sidebar'}
        >
          <PinIcon pinned={pinned} />
          <span className="sidebar__pin-label">
            {pinned ? 'Unpin sidebar' : 'Pin sidebar'}
          </span>
        </button>
      </div>
    </aside>
  )
}
