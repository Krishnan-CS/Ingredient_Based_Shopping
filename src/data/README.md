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

Every response is first saved unmodified to `data/raw/openfoodfacts/<fetch-date>/<barcode>.json`,
with a `_source.json` naming the endpoint and licence. The snapshots for the 35 sample products
are committed. To save fresh snapshots without changing `products.json`, run:

```sh
npm run import:off -- --snapshot-only
```

### Loading into the database

The running app reads the catalog from PostgreSQL, not from these files. The loader validates
the files first; if anything is invalid it loads nothing. Otherwise it replaces the catalog in
one transaction:

```sh
cd backend && python -m app.ingest.load --source sample   # docker compose runs this on start
```

Re-running it is safe: each product is stored once, products removed from `products.json` are
deleted, and preference profiles are never touched.

After changing the sample catalog or the vocabulary, regenerate the API/browser parity cases:

```sh
npx tsx scripts/gen-sample-filter-vectors.ts   # writes shared/test-vectors/sample-filters.json
```

## `vocabulary.json`: ingredients, synonyms and groups

Generated from `scripts/build-vocabulary.py`. Edit the tables there, then run
`python3 scripts/build-vocabulary.py`. Every group has a `rationale` explaining
what it includes and what it leaves out. For example, "Palm oil and derivatives" does not
include unspecified "vegetable oil", because the label does not say it is palm.

## India catalog (Open Food Facts export)

The running app's catalog is every Open Food Facts product tagged for India, loaded from OFF's full
Parquet export on Hugging Face ([`openfoodfacts/product-database`](https://huggingface.co/datasets/openfoodfacts/product-database)).

- **Snapshots:** `data/raw/openfoodfacts/<export-date>/` holds `india.parquet` (the India rows, selected
  columns), `ingredients-taxonomy.json.gz` (OFF's ingredient taxonomy, for resolving parents) and
  `meta.json` (export URL and revision, counts, licence). A load always reads a snapshot, never the network,
  so the same snapshot gives the same catalog.
- **Licence and share-alike:** OFF data is under the [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
  The snapshots and the loaded catalog are derived databases under the same licence, crediting
  "Open Food Facts contributors" (every view of the app shows the credit). If the app is offered publicly, the
  derived database must also be offered under the ODbL.
- **Curation:** `scripts/build-vocabulary.py` (synonyms, taxonomy ids, stop list, allergen tags),
  `src/data/curation/overrides/<barcode>.json` (per-product fixes) and `src/data/curation/off-category-map.json`
  (OFF category → our category). Each load writes a coverage report to
  `data/reports/coverage-<source>-<snapshot>.json`, listing unrecognised text by how many products use it.

### Refreshing

```sh
cd backend
python -m app.ingest.off_export download           # resumable; ~7.8 GB into $OFF_EXPORT_DIR (data/off-export)
python -m app.ingest.off_export extract            # writes data/raw/openfoodfacts/<export-date>/
python -m app.ingest.load --source off-india --snapshot <export-date>
```

`extract --remote` reads the export straight from Hugging Face instead of a downloaded copy. After a curation
change, rebuild the vocabulary (`python3 scripts/build-vocabulary.py`) and reload from the same snapshot; no
download is needed. `python -m app.ingest.load --source sample` goes back to the 35-product sample.

### Coverage history

Recognised share of ingredient entries in products that have an ingredient list (snapshot 2026-12-08:
25,841 India products, 3,314 skipped without a name, 22,527 loaded, 14,574 of them with no ingredient list).

| Round | Change | Entries | Recognised | Complete / partial labels |
|---|---|---:|---:|---:|
| 0 | Sample vocabulary plus taxonomy ids | 107,289 | 60,572 (56.5 %) | 1,356 / 6,597 |
| 1 | Parser fragments dropped ("ii", "Rt", INS footnote) | 104,310 | 60,542 (58.0 %) | |
| 2 | 29 ingredients added (pulses, oils, dairy, herbs, fruit, tea, coffee); flavouring, sweetener and other synonyms | 104,310 | 65,581 (62.9 %) | |
| 3 | Headers, advisories, nutrition and packaging text dropped; declarations ("contains permitted natural colour") mapped to their class; 20 ingredients added; regional names (rawa, poha, badam, gingelly oil) | 103,515 | 67,951 (65.6 %) | 2,106 / 5,847 |
| 4 | Spot-check fixes (below): hydrolysed groundnut protein counted as Peanuts; hydrogenated and combined palm entries and label misspellings ("Palmolen", "Paimolein") counted as Palm oil | 103,515 | 67,965 (65.7 %) | 2,107 / 5,846 |

Target: 65 % (lowered from 85 %). About 12,000 unrecognised entries are additive codes (e330, INS 471): the
vocabulary has additive classes ("Emulsifier", "Preservative") but no individual additives, so codes stay
unrecognised. The rest of the gap is a long tail: after round 3 no remaining food ingredient text appears in
more than about 20 products. Products tagged for India also include some cosmetics (aqua, phenoxyethanol);
they stay "partial" and are never recommended.

### Spot-check (snapshot 2026-12-08)

30 products drawn at random with a fixed seed (10 complete labels, 10 partial, 10 with a diet "yes") were read
against their label text in the snapshot, which is what their OFF pages show. None was wrongly "yes" for a diet.
Checks over the whole catalog:

- **Diets:** none of the 2,071 products marked vegetarian "yes" mentions meat, fish, egg, gelatin or collagen in
  its label text (outside allergen advisories).
- **Exclusions:** among the 6,262 products that pass "exclude palm oil" and the 7,412 that pass "exclude
  peanuts", no recognised ingredient mentions palm oil or peanuts. Before round 4 this check found two gaps,
  now fixed: "Hydrogenated palm oil" resolved to hydrogenated fat through the taxonomy, and "hydrolysed
  groundnut protein" was its own term, so excluding Peanuts did not remove it.

What remains is in unrecognised text, so those products are "partial": they show "Some ingredients not
recognised" and are never recommended.

- Misspellings beyond reach ("PALMI", "Palmol").
- Products whose OFF parse is in another language than the English text shown: OFF parses the product's main
  language, sometimes Arabic or French.
- Words OFF's parser lost ("Hydrolyzed vegetable protein (peanut)" parsed without "peanut").

Known judgement calls:
- Groundnut (peanut) oil is its own ingredient. Excluding "Peanuts" leaves it in, and excluding the
  "Nuts and peanuts" group removes it.
- Unspecified "mixed spices" does not stop a Jain "yes", though such mixes can contain onion or garlic powder.
