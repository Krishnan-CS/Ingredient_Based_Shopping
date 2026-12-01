import { createContext, useContext } from 'react'
import type { LoadedCatalog } from '../sources/loadCatalog'

export const CatalogContext = createContext<LoadedCatalog | null>(null)

export function useCatalog(): LoadedCatalog {
  const catalog = useContext(CatalogContext)
  if (!catalog) throw new Error('useCatalog must be used inside <CatalogProvider>')
  return catalog
}
