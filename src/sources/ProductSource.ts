import type { RawCatalog } from '../domain/catalog'

/**
 * Where catalog data comes from. The sample catalog is one implementation;
 * retailer adapters (Instamart, Amazon) will be others. Search and browsing
 * only see the validated result, so adding a source changes neither.
 */
export interface ProductSource {
  id: string
  load(): Promise<RawCatalog>
}
