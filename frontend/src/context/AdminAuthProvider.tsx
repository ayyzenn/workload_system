import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { ADMIN_SESSION_STORAGE_KEY } from '@/context/types'

const ADMIN_USERNAME = 'admin'
const ADMIN_PASSWORD = 'admin@123'
const SESSION_VALUE = '1'

function readSessionAuthenticated(): boolean {
  try {
    return sessionStorage.getItem(ADMIN_SESSION_STORAGE_KEY) === SESSION_VALUE
  } catch {
    return false
  }
}

type AdminAuthContextValue = {
  isAuthenticated: boolean
  login: (username: string, password: string) => boolean
  logout: () => void
}

const AdminAuthContext = createContext<AdminAuthContextValue | null>(null)

type AdminAuthProviderProps = {
  children: ReactNode
}

export function AdminAuthProvider({ children }: AdminAuthProviderProps) {
  const [isAuthenticated, setIsAuthenticated] = useState(readSessionAuthenticated)

  const login = useCallback((username: string, password: string) => {
    const ok =
      username.trim() === ADMIN_USERNAME && password === ADMIN_PASSWORD
    if (!ok) {
      return false
    }
    try {
      sessionStorage.setItem(ADMIN_SESSION_STORAGE_KEY, SESSION_VALUE)
    } catch {
      return false
    }
    setIsAuthenticated(true)
    return true
  }, [])

  const logout = useCallback(() => {
    try {
      sessionStorage.removeItem(ADMIN_SESSION_STORAGE_KEY)
    } catch {
      /* ignore */
    }
    setIsAuthenticated(false)
  }, [])

  const value = useMemo(
    () => ({ isAuthenticated, login, logout }),
    [isAuthenticated, login, logout],
  )

  return (
    <AdminAuthContext.Provider value={value}>{children}</AdminAuthContext.Provider>
  )
}

export function useAdminAuth(): AdminAuthContextValue {
  const ctx = useContext(AdminAuthContext)
  if (ctx == null) {
    throw new Error('useAdminAuth must be used within AdminAuthProvider')
  }
  return ctx
}