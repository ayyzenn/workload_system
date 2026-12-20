import { apiClient } from '@/services/client'
import { unwrap } from '@/services/http'
import type { HealthResponse } from '@/services/types'

export const healthApi = {
  /** Backend liveness probe (not under /api/v1). */
  check(): Promise<HealthResponse> {
    return unwrap(apiClient.get<HealthResponse>('/health'))
  },
}
