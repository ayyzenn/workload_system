import type { AxiosResponse } from 'axios'
import { apiClient } from '@/services/client'
import type { Paginated } from '@/services/types'

/** Unwrap Axios responses to payload data. */
export async function unwrap<T>(promise: Promise<AxiosResponse<T>>): Promise<T> {
  const response = await promise
  return response.data
}

type CrudApi<TEntity, TCreate, TUpdate, TListParams extends object> = {
  list: (params?: TListParams) => Promise<Paginated<TEntity>>
  get: (id: number) => Promise<TEntity>
  create: (payload: TCreate) => Promise<TEntity>
  update: (id: number, payload: TUpdate) => Promise<TEntity>
  remove: (id: number) => Promise<void>
}

/** Shared list/get/create/update/delete client for resource modules. */
export function createCrudApi<
  TEntity,
  TCreate,
  TUpdate = TCreate,
  TListParams extends object = Record<string, unknown>,
>(path: string): CrudApi<TEntity, TCreate, TUpdate, TListParams> {
  return {
    list(params: TListParams = {} as TListParams) {
      return unwrap(apiClient.get<Paginated<TEntity>>(path, { params }))
    },
    get(id: number) {
      return unwrap(apiClient.get<TEntity>(`${path}/${id}`))
    },
    create(payload: TCreate) {
      return unwrap(apiClient.post<TEntity>(path, payload))
    },
    update(id: number, payload: TUpdate) {
      return unwrap(apiClient.put<TEntity>(`${path}/${id}`, payload))
    },
    async remove(id: number) {
      await apiClient.delete(`${path}/${id}`)
    },
  }
}
