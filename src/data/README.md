# Catalog data

## `products.json`: sample catalog

Label data (product name, brand, quantity, ingredients, nutrition) comes from
[Open Food Facts](https://world.openfoodfacts.org) (OFF), a crowdsourced
open database of food products.

- **Licence:** the OFF database is available under the
  [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
  This file is a derived database. It is shared under the same licence and
  credits "Open Food Facts contributors". The app shows that credit in its footer.
  No product images are used.
- **Provenance:** every product has a `gtin` (barcode) and a `provenance` block
  with a link to its OFF page and the date it was fetched.
- **Curation:** OFF records are crowdsourced and often typed from pack photos.
  After import, entries were checked and corrected by hand: OCR slips
  ("lodised" → "Iodised"), our own `category`, and explicit ingredient `id`s
  where label wording is too verbose to match a synonym.
- **Prices:** OFF has no prices, so `offers` is empty and the app shows
  "Price unavailable". Retailer adapters will add offers later, joined by `gtin`.
- **Accuracy:** recipes change and labels vary by pack. This is sample data for
  a prototype. Always check the pack.

### Re-running the import

```sh
# 1. Edit scripts/off-barcodes.txt  (one "<barcode> <Category>" per line)
npm run import:off                         # fetch new products; keep curated ingredient lists
npm run import:off -- --only=8901719134845 # refresh one product
npm run import:off -- --refresh-ingredients  # overwrite curated ingredient lists too
npm run catalog:check                      # list unresolved ingredient text
```

The importer only calls the product endpoint, one request at a time at most once
per second, and backs off when OFF rate-limits it. Neither the app nor the tests
call OFF.

## `vocabulary.json`: ingredients, synonyms and groups

Generated from `scripts/build-vocabulary.py`. Edit the tables there, then run
`python3 scripts/build-vocabulary.py`. Every group has a `rationale` explaining
what it includes and what it leaves out. For example, "Palm oil and derivatives" does not
include unspecified "vegetable oil", because the label does not say it is palm.
