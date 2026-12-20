import {
  MutationCache,
  QueryClient,
  QueryClientProvider,
} from '@tanstack/react-query'
import { BrowserRouter } from 'react-router-dom'
import { useEffect, type ReactNode } from 'react'
import { AdminAuthProvider } from '@/context/AdminAuthProvider'
import { ThemeProvider } from '@/context/ThemeProvider'
import { ToastProvider } from '@/context/ToastProvider'
import { WorkingTermProvider } from '@/context/WorkingTermProvider'
import {
  broadcastInvalidate,
  subscribeCrossTabInvalidate,
  type QueryKeyPrefix,
} from '@/utils/crossTabSync'
import { createInvalidateScheduler } from '@/utils/liveInvalidateGate'
import { subscribeLiveInvalidate } from '@/utils/liveSync'

type CrossTabMutationMeta = {
  /**
   * Narrow keys to broadcast to other same-origin tabs.
   * Omit to rely on SSE path-narrowed invalidate (avoids 15-domain stampede).
   * `false` skips BroadcastChannel for this mutation.
   */
  crossTabInvalidate?: false | readonly QueryKeyPrefix[]
}

const mutationCache = new MutationCache({
  onSuccess: (_data, _variables, _onMutateResult, mutation) => {
    const meta = mutation.meta as CrossTabMutationMeta | undefined
    if (meta?.crossTabInvalidate === false) {
      return
    }
    // Only BC when the mutation opts into narrow keys. Default full-domain
    // broadcast × N tabs was the main multi-tab refetch amplifier; SSE already
    // notifies every client with path-narrowed keys.
    if (meta?.crossTabInvalidate) {
      broadcastInvalidate(meta.crossTabInvalidate)
    }
  },
})

const queryClient = new QueryClient({
  mutationCache,
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: 30_000,
      throwOnError: false,
    },
    mutations: {
      throwOnError: false,
    },
  },
})

function CrossTabQuerySync() {
  useEffect(() => {
    const scheduler = createInvalidateScheduler(
      (keys) => {
        for (const key of keys) {
          void queryClient.invalidateQueries({ queryKey: [...key] })
        }
      },
      {
        // SSE is paused while hidden — refresh only what this tab is showing.
        onVisibleCatchUp: () => {
          void queryClient.invalidateQueries({ refetchType: 'active' })
        },
      },
    )
    const unsubTab = subscribeCrossTabInvalidate(scheduler.enqueue)
    const unsubLive = subscribeLiveInvalidate(scheduler.enqueue)
    return () => {
      unsubTab()
      unsubLive()
      scheduler.dispose()
    }
  }, [])
  return null
}

type AppProvidersProps = {
  children: ReactNode
}

export function AppProviders({ children }: AppProvidersProps) {
  return (
    <QueryClientProvider client={queryClient}>
      <CrossTabQuerySync />
      <ThemeProvider>
        <AdminAuthProvider>
          <WorkingTermProvider>
            <ToastProvider>
              {/* Urgent commits: transitioned updates left Workload painted for seconds while Preferences (~47k nodes) rendered. */}
              <BrowserRouter useTransitions={false}>{children}</BrowserRouter>
            </ToastProvider>
          </WorkingTermProvider>
        </AdminAuthProvider>
      </ThemeProvider>
    </QueryClientProvider>
  )
}
