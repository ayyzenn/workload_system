import { Navigate, Route, Routes } from 'react-router-dom'
import type { ReactNode } from 'react'
import { AppLayout } from '@/layouts/AppLayout'
import { LoginPage } from '@/pages/LoginPage'
import { RequireAuth } from '@/routes/RequireAuth'
import { AuditPage } from '@/pages/AuditPage'
import { BatchAdvisorsPage } from '@/pages/BatchAdvisorsPage'
import { CatalogPage } from '@/pages/CatalogPage'
import { CoursesPage } from '@/pages/CoursesPage'
import { DepartmentsPage } from '@/pages/DepartmentsPage'
import { ElectivesPage } from '@/pages/ElectivesPage'
import { HomePage } from '@/pages/HomePage'
import { PlaceholderPage } from '@/pages/PlaceholderPage'
import { PreferencesPage } from '@/pages/PreferencesPage'
import { SettingsPage } from '@/pages/SettingsPage'
import { TeachersPage } from '@/pages/TeachersPage'
import { UnassignedCoursesPage } from '@/pages/UnassignedCoursesPage'
import { WorkloadPage } from '@/pages/WorkloadPage'
import { FEATURE_NAV_ITEMS } from '@/routes/nav'

const PAGE_BY_PATH: Record<string, ReactNode> = {
  preferences: <PreferencesPage />,
  workload: <WorkloadPage />,
  unassigned: <UnassignedCoursesPage />,
  electives: <ElectivesPage />,
  departments: <DepartmentsPage />,
  teachers: <TeachersPage />,
  'batch-advisors': <BatchAdvisorsPage />,
  courses: <CoursesPage />,
  catalog: <CatalogPage />,
  audit: <AuditPage />,
  settings: <SettingsPage />,
}

export function AppRouter() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppLayout />}>
          <Route index element={<HomePage />} />
          {FEATURE_NAV_ITEMS.map((item) => {
            const path = item.to.replace(/^\//, '')
            const element = PAGE_BY_PATH[path] ?? (
              <PlaceholderPage title={item.label} />
            )
            return <Route key={item.to} path={path} element={element} />
          })}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Route>
    </Routes>
  )
}
