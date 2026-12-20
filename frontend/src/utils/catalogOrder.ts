/** Stable display order for department / program codes: CS → SE → AI → SH → EE_CE → A–Z. */

const CANONICAL_RANK: Record<string, number> = {
  CS: 0,
  SE: 1,
  AI: 2,
  SH: 10,
  EE_CE: 11,
}

const ALIAS_TO_CANONICAL: Record<string, string> = {
  'S&H': 'SH',
  'H&S': 'SH',
  SANDH: 'SH',
  EE: 'EE_CE',
  EECE: 'EE_CE',
}

export const DEFAULT_CATALOG_RANK = 100

/** Uppercase / trim a code and map common aliases (S&H → SH, EE → EE_CE). */
export function normalizeCatalogCode(code: string | null | undefined): string {
  if (!code) {
    return ''
  }
  const raw = code.trim().toUpperCase()
  const compact = raw.replace(/\s+/g, '')
  return ALIAS_TO_CANONICAL[compact] ?? ALIAS_TO_CANONICAL[raw] ?? raw
}

/** Numeric sort rank for a department or program code. */
export function catalogCodeSortRank(code: string | null | undefined): number {
  const key = normalizeCatalogCode(code)
  if (!key) {
    return DEFAULT_CATALOG_RANK + 1
  }
  return CANONICAL_RANK[key] ?? DEFAULT_CATALOG_RANK
}

/** Compare two codes by rank, then alphabetically. */
export function compareCatalogCodes(
  a: string | null | undefined,
  b: string | null | undefined,
): number {
  const rankDiff = catalogCodeSortRank(a) - catalogCodeSortRank(b)
  if (rankDiff !== 0) {
    return rankDiff
  }
  return normalizeCatalogCode(a).localeCompare(normalizeCatalogCode(b))
}

/** Sort items by a catalog code getter; optional name tiebreaker. */
export function sortByCatalogCode<T>(
  items: readonly T[],
  getCode: (item: T) => string | null | undefined,
  getName?: (item: T) => string | null | undefined,
): T[] {
  return [...items].sort((a, b) => {
    const codeCmp = compareCatalogCodes(getCode(a), getCode(b))
    if (codeCmp !== 0) {
      return codeCmp
    }
    if (getName) {
      return (getName(a) ?? '').localeCompare(getName(b) ?? '')
    }
    return 0
  })
}
