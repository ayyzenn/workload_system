/** Shared API types aligned with FastAPI error/response envelopes. */

export type ApiErrorBody = {
  code: string
  message: string
  details?: unknown
}

export type Paginated<T> = {
  items: T[]
  total: number
  skip: number
  limit: number
}

export type PaginationParams = {
  skip?: number
  limit?: number
}

export type SearchParams = PaginationParams & {
  q?: string
}

export type HealthResponse = {
  status: string
  app: string
  env: string
}
