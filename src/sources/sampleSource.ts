import products from '../data/products.json'
import vocabulary from '../data/vocabulary.json'
import type { ProductSource } from './ProductSource'

/** The bundled sample catalog: real labels from Open Food Facts (ODbL), curated. */
export const sampleSource: ProductSource = {
  id: 'sample',
  load: async () => ({ vocabulary, products }),
}
