import { API_PREFIX } from '@/services/constants'
import { apiClient } from '@/services/client'
import { unwrap } from '@/services/http'
import type { Paginated, SearchParams } from '@/services/types'

export type AuditLog = {
  id: number
  occurred_at: string
  action: string
  message: string
  entity_type: string | null
  entity_id: number | null
  actor: string
  actor_ip: string | null
  actor_label: string | null
  details: Record<string, unknown> | null
}

export type AuditListParams = SearchParams & {
  action?: string
}

export const auditApi = {
  list(params: AuditListParams = {}): Promise<Paginated<AuditLog>> {
    return unwrap(
      apiClient.get<Paginated<AuditLog>>(`${API_PREFIX}/audit`, { params }),
    )
  },
}
