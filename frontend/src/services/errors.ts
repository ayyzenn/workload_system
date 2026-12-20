import axios from 'axios'
import type { ApiErrorBody } from '@/services/types'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details?: unknown

  constructor(
    message: string,
    options: { status: number; code: string; details?: unknown },
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = options.status
    this.code = options.code
    this.details = options.details
  }
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) {
    return error
  }

  if (axios.isAxiosError(error)) {
    const status = error.response?.status ?? 0
    const data = error.response?.data as ApiErrorBody | undefined

    if (data && typeof data.message === 'string') {
      return new ApiError(data.message, {
        status,
        code: data.code ?? 'http_error',
        details: data.details,
      })
    }

    if (error.code === 'ERR_NETWORK') {
      return new ApiError('Unable to reach the API server', {
        status: 0,
        code: 'network_error',
      })
    }

    if (error.code === 'ECONNABORTED') {
      return new ApiError(
        'The API request timed out. If this was an import, export, or backup, wait before retrying — the server may still be working.',
        {
          status: 0,
          code: 'timeout',
        },
      )
    }

    return new ApiError(error.message || 'Unexpected API error', {
      status,
      code: 'http_error',
    })
  }

  if (error instanceof Error) {
    return new ApiError(error.message, {
      status: 0,
      code: 'unknown_error',
    })
  }

  return new ApiError('Unexpected API error', {
    status: 0,
    code: 'unknown_error',
  })
}

export function getErrorMessage(error: unknown): string {
  return toApiError(error).message
}
