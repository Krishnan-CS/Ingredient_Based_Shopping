import { createContext, useContext } from 'react'
import type { TermId, Vocabulary } from '../domain/types'
import type { CatalogService } from '../sources/CatalogService'

export interface CatalogContextValue {
  service: CatalogService
  vocabulary: Vocabulary
  counts: ReadonlyMap<TermId, number>
}

export const CatalogContext = createContext<CatalogContextValue | null>(null)

export function useCatalog(): CatalogContextValue {
  const catalog = useContext(CatalogContext)
  if (!catalog) throw new Error('useCatalog must be used inside <CatalogProvider>')
  return catalog
}
