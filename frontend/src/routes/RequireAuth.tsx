import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAdminAuth } from '@/context/AdminAuthProvider'

export function RequireAuth() {
  const { isAuthenticated } = useAdminAuth()
  const location = useLocation()

  if (!isAuthenticated) {
    const returnTo = `${location.pathname}${location.search}${location.hash}`
    return <Navigate to="/login" replace state={{ from: returnTo }} />
  }

  return <Outlet />
}