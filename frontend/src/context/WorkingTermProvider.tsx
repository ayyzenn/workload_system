import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { WORKING_TERM_STORAGE_KEY } from '@/context/types'
import type { Term } from '@/services'

type WorkingTermContextValue = {
  /** Persisted homepage working-term id, or null if unset / invalid. */
  workingTermId: number | null
  setWorkingTermId: (termId: number | null) => void
  /**
   * Resolve the default term for a page: working term if still present,
   * else backend active term, else first term.
   */
  resolveDefaultTermId: (terms: readonly Term[]) => number | null
}

const WorkingTermContext = createContext<WorkingTermContextValue | null>(null)

function parseStoredTermId(raw: string | null): number | null {
  if (raw == null || raw.trim() === '') {
    return null
  }
  const value = Number(raw)
  return Number.isInteger(value) && value > 0 ? value : null
}

function readStoredTermId(): number | null {
  try {
    return parseStoredTermId(localStorage.getItem(WORKING_TERM_STORAGE_KEY))
  } catch {
    return null
  }
}

export function pickDefaultTermId(
  terms: readonly Term[],
  preferredId: number | null,
): number | null {
  if (terms.length === 0) {
    return null
  }
  if (preferredId != null && terms.some((term) => term.id === preferredId)) {
    return preferredId
  }
  const active = terms.find((term) => term.status === 'active')
  return (active ?? terms[0]).id
}

type WorkingTermProviderProps = {
  children: ReactNode
}

export function WorkingTermProvider({ children }: WorkingTermProviderProps) {
  const [workingTermId, setWorkingTermIdState] = useState<number | null>(() =>
    readStoredTermId(),
  )

  useEffect(() => {
    try {
      if (workingTermId == null) {
        localStorage.removeItem(WORKING_TERM_STORAGE_KEY)
      } else {
        localStorage.setItem(WORKING_TERM_STORAGE_KEY, String(workingTermId))
      }
    } catch {
      // Ignore quota / private-mode failures; in-memory value still works.
    }
  }, [workingTermId])

  useEffect(() => {
    function onStorage(event: StorageEvent) {
      if (event.key !== WORKING_TERM_STORAGE_KEY) {
        return
      }
      setWorkingTermIdState(parseStoredTermId(event.newValue))
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [])

  const setWorkingTermId = useCallback((termId: number | null) => {
    setWorkingTermIdState(termId)
  }, [])

  const resolveDefaultTermId = useCallback(
    (terms: readonly Term[]) => pickDefaultTermId(terms, workingTermId),
    [workingTermId],
  )

  const value = useMemo(
    () => ({ workingTermId, setWorkingTermId, resolveDefaultTermId }),
    [workingTermId, setWorkingTermId, resolveDefaultTermId],
  )

  return (
    <WorkingTermContext.Provider value={value}>
      {children}
    </WorkingTermContext.Provider>
  )
}

export function useWorkingTerm() {
  const context = useContext(WorkingTermContext)
  if (!context) {
    throw new Error('useWorkingTerm must be used within WorkingTermProvider')
  }
  return context
}
