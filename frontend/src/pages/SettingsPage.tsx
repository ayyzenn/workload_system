import { useMemo, useRef, useState, type ChangeEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { ConfirmDialog } from '@/components/ConfirmDialog'
import { ThemeSwitch } from '@/components/ThemeSwitch'
import { PageHeader } from '@/components/PageHeader'
import { useTheme } from '@/context/ThemeProvider'
import { useToast } from '@/context/ToastProvider'
import { getApiBaseUrl, getErrorMessage, systemApi } from '@/services'
import { broadcastInvalidate } from '@/utils/crossTabSync'
import { downloadSavedBackup } from '@/utils/serverBackupDownload'
import './SettingsPage.css'

const APP_VERSION = '2.3.1'
const APP_VERSION_NOTE =
  'Incremental UI and export refinements (filters, Excel exports, Preferences board).'

export function SettingsPage() {
  const { theme } = useTheme()
  const { pushToast } = useToast()
  const queryClient = useQueryClient()
  const importInputRef = useRef<HTMLInputElement | null>(null)

  const [resetOpen, setResetOpen] = useState(false)
  const [importOpen, setImportOpen] = useState(false)
  const [pendingImportPayload, setPendingImportPayload] = useState<
    Record<string, unknown> | null
  >(null)
  const [adminToken, setAdminToken] = useState('')
  const [isResetting, setIsResetting] = useState(false)
  const [isExporting, setIsExporting] = useState(false)
  const [isImporting, setIsImporting] = useState(false)

  function closeAdminDialogs() {
    if (isResetting || isExporting || isImporting) return
    setResetOpen(false)
    setImportOpen(false)
    setPendingImportPayload(null)
    setAdminToken('')
  }

  const lanStatus = useMemo(() => {
    if (typeof window === 'undefined') {
      return null
    }
    const host = window.location.hostname
    const uiUrl = window.location.origin
    const apiUrl = getApiBaseUrl()
    const isLan =
      host !== 'localhost' && host !== '127.0.0.1' && Boolean(host)
    return { host, uiUrl, apiUrl, isLan }
  }, [])

  async function handleResetConfirm() {
    setIsResetting(true)
    try {
      const result = await systemApi.resetAllData(adminToken)
      setResetOpen(false)
      setAdminToken('')
      await queryClient.invalidateQueries()
      broadcastInvalidate()
      pushToast({
        tone: 'success',
        title: 'Data reset',
        description: result.message,
      })
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Reset failed',
        description: getErrorMessage(error),
      })
    } finally {
      setIsResetting(false)
    }
  }

  async function handleExportAll() {
    setIsExporting(true)
    try {
      const result = await systemApi.exportAll()
      pushToast(
        await downloadSavedBackup(
          result,
          systemApi.downloadSettingsBackup,
          'Backup exported',
        ),
      )
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Export failed',
        description: getErrorMessage(error),
      })
    } finally {
      setIsExporting(false)
    }
  }

  async function handleImportFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    try {
      const text = await file.text()
      const payload = JSON.parse(text) as Record<string, unknown>
      setPendingImportPayload(payload)
      setAdminToken('')
      setImportOpen(true)
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Import failed',
        description: getErrorMessage(error),
      })
    }
  }

  async function handleImportConfirm() {
    if (!pendingImportPayload) return
    setIsImporting(true)
    try {
      await systemApi.importAll(pendingImportPayload)
      setImportOpen(false)
      setPendingImportPayload(null)
      setAdminToken('')
      await queryClient.invalidateQueries()
      broadcastInvalidate()
      pushToast({
        tone: 'success',
        title: 'Backup imported',
        description: 'System configuration restored from backup file.',
      })
    } catch (error) {
      pushToast({
        tone: 'danger',
        title: 'Import failed',
        description: getErrorMessage(error),
      })
    } finally {
      setIsImporting(false)
    }
  }

  return (
    <section className="settings-page">
      <PageHeader
        title="Settings"
        description="Theme, version, and data controls."
      />

      <div className="info-card-grid">
        <article className="info-card surface">
          <p className="info-card__eyebrow">Appearance</p>
          <h3 className="info-card__title">Theme</h3>
          <p className="info-card__body">
            Active mode:{' '}
            <strong>{theme === 'dark' ? 'Dark' : 'Light'}</strong>
          </p>
          <div className="info-card__action">
            <ThemeSwitch />
          </div>
        </article>

        <article className="info-card surface">
          <p className="info-card__eyebrow">About</p>
          <h3 className="info-card__title">Application</h3>
          <p className="info-card__body">Faculty Workload Management System</p>
          <p className="info-card__value">v{APP_VERSION}</p>
          <p className="info-card__body">{APP_VERSION_NOTE}</p>
        </article>

        {lanStatus ? (
          <article className="info-card surface">
            <p className="info-card__eyebrow">LAN status</p>
            <h3 className="info-card__title">Listen URLs</h3>
            <p className="info-card__body">
              UI: <strong>{lanStatus.uiUrl}</strong>
            </p>
            <p className="info-card__body">
              {lanStatus.isLan
                ? 'Accessed via LAN.'
                : 'Local access only. Use this machine’s LAN IP to share with others.'}
            </p>
          </article>
        ) : null}

        <article className="info-card surface info-card--danger">
          <p className="info-card__eyebrow">Backup</p>
          <h3 className="info-card__title">Export / Import all</h3>
          <p className="info-card__body">
            Export saves a full backup on the server and downloads a copy to
            this browser. Import restores it and replaces current data.
          </p>
          <div className="settings-page__actions">
            <button
              type="button"
              className="btn btn--ghost"
              onClick={() => {
                void handleExportAll()
              }}
              disabled={isExporting || isImporting || isResetting}
            >
              {isExporting ? 'Exporting…' : 'Export all'}
            </button>
            <button
              type="button"
              className="btn btn--ghost"
              onClick={() => importInputRef.current?.click()}
              disabled={isImporting || isExporting || isResetting}
            >
              {isImporting ? 'Importing…' : 'Import all'}
            </button>
            <input
              ref={importInputRef}
              type="file"
              accept="application/json,.json"
              className="settings-page__file-input"
              onChange={(event) => {
                void handleImportFileChange(event)
              }}
            />
          </div>
        </article>

        <article className="info-card surface info-card--danger">
          <p className="info-card__eyebrow">Danger zone</p>
          <h3 className="info-card__title">Reset all</h3>
          <p className="info-card__body">
            Permanently deletes everything in the database: departments, courses,
            faculty, preferences, workload, electives, rules, and audit history.
          </p>
          <div className="info-card__action">
            <button
              type="button"
              className="btn btn--danger"
              onClick={() => {
                setAdminToken('')
                setResetOpen(true)
              }}
              disabled={isResetting || isImporting || isExporting}
            >
              Reset all
            </button>
          </div>
        </article>
      </div>

      <ConfirmDialog
        open={importOpen}
        title="Import backup?"
        message="Restores the full system snapshot from the selected backup file, including audit history. Current application data and audit logs are replaced. This cannot be undone."
        confirmLabel="Import"
        danger
        busy={isImporting}
        onConfirm={() => {
          void handleImportConfirm()
        }}
        onCancel={closeAdminDialogs}
      />

      <ConfirmDialog
        open={resetOpen}
        title="Reset all data?"
        message="This wipes the entire database — departments, courses, faculty, preferences, workload, electives, rules, and audit history. Export a backup first if you might need it. Requires the administrator token from FWMS_ADMIN_TOKEN. This cannot be undone."
        confirmLabel="Wipe everything"
        danger
        busy={isResetting}
        requireAdminToken
        adminToken={adminToken}
        onAdminTokenChange={setAdminToken}
        onConfirm={() => {
          void handleResetConfirm()
        }}
        onCancel={closeAdminDialogs}
      />
    </section>
  )
}
