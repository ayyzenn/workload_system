import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  preferencesApi,
  type OfferingGroup,
  type PreferenceBoardResponse,
  type PreferenceBoardRow,
  type PreferenceBoardRowPatchResponse,
  type PreferenceBoardRowUpdate,
  type PreferenceLoadStatus,
  type PreferencePayload,
} from '@/services'
import { focusedRefetchInterval } from '@/utils/livePolling'

export const preferenceBoardKey = (termId: number | null) =>
  ['preferences', 'board', termId] as const

export function usePreferenceBoard(termId: number | null) {
  return useQuery({
    queryKey: preferenceBoardKey(termId),
    queryFn: () => preferencesApi.board(termId as number),
    enabled: termId != null && termId > 0,
    staleTime: 60_000,
    refetchInterval: () => focusedRefetchInterval(),
    refetchIntervalInBackground: false,
    refetchOnWindowFocus: false,
  })
}

function invalidateBoard(queryClient: ReturnType<typeof useQueryClient>, termId: number | null) {
  if (termId != null) {
    return queryClient.invalidateQueries({ queryKey: preferenceBoardKey(termId) })
  }
  return Promise.resolve()
}

function removeRowsFromBoard(
  board: PreferenceBoardResponse,
  ids: Iterable<number>,
): PreferenceBoardResponse {
  const idSet = ids instanceof Set ? ids : new Set(ids)
  if (idSet.size === 0) {
    return board
  }
  return {
    ...board,
    groups: board.groups
      .map((group) => ({
        ...group,
        rows: group.rows.filter((row) => !idSet.has(row.id)),
      }))
      .filter((group) => {
        // Drop empty Repeat/MS shells; page-level Add recreates them.
        if (
          group.offering_group === 'repeat' ||
          group.offering_group === 'ms_cs' ||
          group.offering_group === 'ms_ds' ||
          group.offering_group === 'graduate'
        ) {
          return group.rows.length > 0
        }
        return true
      }),
  }
}

function patchBoardAfterRowSave(
  board: PreferenceBoardResponse,
  patch: PreferenceBoardRowPatchResponse,
): PreferenceBoardResponse {
  const loadById = new Map<number, PreferenceLoadStatus | null>(
    patch.load_statuses.map((item) => [item.offering_id, item.load_status]),
  )
  return {
    ...board,
    groups: board.groups.map((group) => ({
      ...group,
      rows: group.rows.map((row) => {
        const nextRow: PreferenceBoardRow =
          row.id === patch.row.id ? patch.row : row
        if (!loadById.has(nextRow.id)) {
          return nextRow
        }
        const loadStatus = loadById.get(nextRow.id) ?? null
        if (nextRow.load_status === loadStatus) {
          return nextRow
        }
        return { ...nextRow, load_status: loadStatus }
      }),
    })),
  }
}

type BoardMutationContext = {
  previous: PreferenceBoardResponse | undefined
  termId: number | null
}

export type BulkOfferingDeleteResult = {
  requestedIds: number[]
  deletedIds: number[]
  failedIds: number[]
  firstError?: unknown
}

function uniqueIds(ids: number[]): number[] {
  return [...new Set(ids)]
}

async function deleteOfferingsSettled(
  ids: number[],
): Promise<BulkOfferingDeleteResult> {
  const requestedIds = uniqueIds(ids)
  if (requestedIds.length === 0) {
    return { requestedIds, deletedIds: [], failedIds: [] }
  }

  const results = await Promise.allSettled(
    requestedIds.map((id) => preferencesApi.remove(id)),
  )

  const deletedIds: number[] = []
  const failedIds: number[] = []
  let firstError: unknown
  results.forEach((result, index) => {
    const id = requestedIds[index]
    if (result.status === 'fulfilled') {
      deletedIds.push(id)
      return
    }
    failedIds.push(id)
    firstError ??= result.reason
  })

  return { requestedIds, deletedIds, failedIds, firstError }
}

async function optimisticRemoveRows(
  queryClient: ReturnType<typeof useQueryClient>,
  termId: number | null,
  ids: number[],
): Promise<BoardMutationContext> {
  const key = preferenceBoardKey(termId)
  await queryClient.cancelQueries({ queryKey: key })
  const previous = queryClient.getQueryData<PreferenceBoardResponse>(key)
  if (previous && termId != null) {
    queryClient.setQueryData(key, removeRowsFromBoard(previous, ids))
  }
  return { previous, termId }
}

function restoreBoard(
  queryClient: ReturnType<typeof useQueryClient>,
  termId: number | null,
  previous: PreferenceBoardResponse | undefined,
) {
  if (termId != null && previous) {
    queryClient.setQueryData(preferenceBoardKey(termId), previous)
  }
}

function keepSuccessfulDeletes(
  queryClient: ReturnType<typeof useQueryClient>,
  termId: number | null,
  previous: PreferenceBoardResponse | undefined,
  deletedIds: number[],
) {
  if (termId == null || !previous) {
    return
  }
  queryClient.setQueryData(
    preferenceBoardKey(termId),
    removeRowsFromBoard(previous, deletedIds),
  )
}

export function useUpdatePreferenceBoardRow(termId: number | null) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      id,
      payload,
    }: {
      id: number
      payload: PreferenceBoardRowUpdate
    }) => preferencesApi.updateBoardRow(id, payload),
    onSuccess: (patch) => {
      if (termId == null) {
        return
      }
      const key = preferenceBoardKey(termId)
      const previous = queryClient.getQueryData<PreferenceBoardResponse>(key)
      if (previous) {
        queryClient.setQueryData(key, patchBoardAfterRowSave(previous, patch))
      }
    },
  })
}

export function useCreatePreferenceOffering(termId: number | null) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: PreferencePayload) => preferencesApi.create(payload),
    onSuccess: async () => {
      await invalidateBoard(queryClient, termId)
    },
  })
}

export function useDeletePreferenceOffering(termId: number | null) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => preferencesApi.remove(id),
    onMutate: async (id) => optimisticRemoveRows(queryClient, termId, [id]),
    onError: (_error, _id, context) => {
      restoreBoard(queryClient, context?.termId ?? termId, context?.previous)
    },
    onSettled: async () => {
      await invalidateBoard(queryClient, termId)
    },
  })
}

export function useDeletePreferenceOfferings(termId: number | null) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: deleteOfferingsSettled,
    onMutate: async (ids) =>
      optimisticRemoveRows(queryClient, termId, uniqueIds(ids)),
    onSuccess: (result, _ids, context) => {
      const boardTermId = context?.termId ?? termId
      // Keep only successful deletes removed. Failed rows come back from
      // the snapshot so a single rejected DELETE cannot resurrect the rest.
      keepSuccessfulDeletes(
        queryClient,
        boardTermId,
        context?.previous,
        result.deletedIds,
      )
    },
    onError: (_error, _ids, context) => {
      restoreBoard(queryClient, context?.termId ?? termId, context?.previous)
    },
    onSettled: async (_result, _error, _ids, context) => {
      await invalidateBoard(queryClient, context?.termId ?? termId)
    },
  })
}

export function useReorderPreferenceBoard(termId: number | null) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: {
      term_id: number
      batch_id: number | null
      offering_group?: OfferingGroup | null
      ordered_ids: number[]
    }) => preferencesApi.reorderBoard(payload),
    onSuccess: (data) => {
      if (termId != null) {
        queryClient.setQueryData(preferenceBoardKey(termId), data)
      }
    },
  })
}

/** Unwired: SaveDraftDialog / LoadDraftDialog are not mounted on PreferencesPage.
Backend `/preferences/drafts` stays live; JSON import/export is the supported UI.
*/
export const preferenceDraftsKey = (termId: number | null) =>
  ['preferences', 'drafts', termId] as const

export function usePreferenceDrafts(termId: number | null) {
  return useQuery({
    queryKey: preferenceDraftsKey(termId),
    queryFn: () => preferencesApi.listDrafts(termId as number),
    enabled: termId != null && termId > 0,
    staleTime: 30_000,
  })
}

export function useCreatePreferenceDraft(termId: number | null) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (name?: string | null) =>
      preferencesApi.createDraft({
        term_id: termId as number,
        name: name?.trim() ? name.trim() : null,
      }),
    onSuccess: async () => {
      if (termId != null) {
        await queryClient.invalidateQueries({ queryKey: preferenceDraftsKey(termId) })
      }
    },
  })
}

export function useLoadPreferenceDraft(termId: number | null) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (draftId: number) => preferencesApi.loadDraft(draftId),
    onSuccess: (data) => {
      if (termId != null) {
        queryClient.setQueryData(preferenceBoardKey(termId), data)
      }
    },
  })
}

export function useDeletePreferenceDraft(termId: number | null) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (draftId: number) => preferencesApi.deleteDraft(draftId),
    onSuccess: async () => {
      if (termId != null) {
        await queryClient.invalidateQueries({ queryKey: preferenceDraftsKey(termId) })
      }
    },
  })
}

export function useCopyPreferenceBoard(termId: number | null) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: { source_term_id: number; target_term_id: number }) =>
      preferencesApi.copyBoard(payload),
    onSuccess: async () => {
      await invalidateBoard(queryClient, termId)
      await queryClient.invalidateQueries({ queryKey: ['workload'] })
    },
  })
}

export function useUnassignPreferences(termId: number | null) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (payload: {
      offering_ids?: number[] | null
      clear_pref1?: boolean
      clear_pref2?: boolean
    }) =>
      preferencesApi.unassign({
        term_id: termId as number,
        offering_ids: payload.offering_ids,
        clear_pref1: payload.clear_pref1 ?? true,
        clear_pref2: payload.clear_pref2 ?? true,
      }),
    onSuccess: async () => {
      await invalidateBoard(queryClient, termId)
      await queryClient.invalidateQueries({ queryKey: ['workload'] })
      await queryClient.invalidateQueries({ queryKey: ['dashboard'] })
    },
  })
}
