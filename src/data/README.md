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
  columns), `ingredients-taxonomy.json.gz` (OFF's ingredient taxonomy, for resolving parents),
  `additives-taxonomy.json.gz` (OFF's additives taxonomy, for generating additive terms) and `meta.json`
  (export URL and revision, counts, licence). A load always reads a snapshot, never the network,
  so the same snapshot gives the same catalog.
- **Licence and share-alike:** OFF data is under the [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
  The snapshots and the loaded catalog are derived databases under the same licence, crediting
  "Open Food Facts contributors" (every view of the app shows the credit). If the app is offered publicly, the
  derived database must also be offered under the ODbL.
- **Curation:** `scripts/build-vocabulary.py` (synonyms, taxonomy ids, stop list, allergen tags),
  `src/data/curation/additives.json` (additive classes, names and diet origin; below),
  `src/data/curation/shelves.json` (shop-by shelves; below), `src/data/curation/quick-exclusions.json` (the
  browse page's "Commonly avoided" switches and the "Fewer additives" preset),
  `src/data/curation/overrides/<barcode>.json` (per-product fixes) and `src/data/curation/off-category-map.json`
  (OFF category → our category). Each load writes a coverage report to
  `data/reports/coverage-<source>-<snapshot>.json`, listing unrecognised text by how many products use it.

### Additives

`scripts/build-vocabulary.py` generates one term per additive used by an India product (356 in snapshot
2026-12-08) from OFF's additives taxonomy in the snapshot. Each is recognised by its E number, INS number and
common name ("E500ii", "INS 500(ii)", "sodium bicarbonate"), and joins a class group: emulsifiers, raising
agents, acidity regulators, antioxidants, preservatives, thickeners and stabilisers, flavour enhancers,
artificial sweeteners, artificial colours, natural colours or glazing agents. `additives.json` overrides OFF
where it is missing or wrong:
- **Classes:** a code listed under a group wins over OFF's class (baking soda is a raising agent, not a
  stabiliser); an additive with no class falls back to its INS number range.
- **Diet origin:** OFF's vegetarian and vegan flags become `dietOrigin`. "no" rules the diet out on any label
  (carmine E120, shellac E904, beeswax E901 for vegan). "maybe" (E471, E472e, E627, E631) makes the diet
  "unknown", unless the entry names a plant source ("E471 (from vegetable oil)") or, for vegetarian and
  eggetarian, the pack carries the green dot. Guanylic and inosinic acid (E626, E630) are "maybe", not OFF's
  "no": both are also made from yeast or by fermentation.
- **Skipped codes:** E441 is gelatin in India (OFF's E441 is a rapeseed additive) and stays the gelatin term.
- **Lecithin:** unspecified lecithin (E322) stays in the soy group, since lecithin in India is usually soy.
- **Hand-written terms:** a hand-written term can carry a diet origin too, in the fifth column of
  `INGREDIENTS` (`vegan=maybe`). It is written to `vocabulary.json` with `"handWritten": true`, and counts only
  when the label lists no parts for the entry; a plant word in the name does not clear it. Set today: chocolate,
  caramel, seasoning, protein isolate and margarine (`vegan=maybe`: may contain milk), noodles
  (`vegetarian=maybe`: may contain egg), and fractionated fat, taurine, unspecified enzymes and gum base (both:
  source not stated). Named microbial and fruit enzymes (lactase, xylanase, bromelain, papain) carry none.
- **Counts as:** the same column can say `as=palm-oil`. The term then also counts as that plainer ingredient,
  with its groups (`"countsAs"` in `vocabulary.json`). A label entry maps to one term, so this is how
  hydrogenated palm, palm kernel, soybean, coconut and cottonseed oil are in "Hydrogenated fats" and still
  match an exclusion of the oil itself or its group.
- **Flavour names:** a flavour's name under a flavouring ("Flavours (Cola)", "(Butterscotch)") counts as known
  when it is on the list in `FLAVOUR_NAMES` (`backend/app/ingest/derive.py`). Names with an animal or allergen
  word ("chicken", "almond", "kesar badam"), or of a sweet usually made with milk, egg, nuts or wheat ("kulfi",
  "butterscotch", "cookie"), are left off, so they keep the label partial and still give text hits.

### Diet marks on the pack

The FSSAI green dot (`en:green-dot-india`, or OFF's `en:vegetarian` label) is stored as the "vegetarian" mark,
the brown dot (`en:brown-dot-india`, `en:non-vegetarian`) as "non-vegetarian", and `en:vegan` as "vegan".
OFF's `en:green-dot` is the European recycling mark and is ignored. The green dot only settles "maybe"
additives for vegetarian and eggetarian; it never outweighs a recognised animal ingredient and never makes a
partial label complete. The brown dot makes every diet "no". Product pages show "Vegetarian mark on pack", so
the claim reads as the manufacturer's.

### Shelves

`shelves.json` lists the shop-by shelves in display order. A product is on a shelf when one of its OFF
category tags is in `offTags`, or its name matches `nameMatch`, unless its name matches `excludeNameMatch`
(whole words, case-insensitive). A product can be on several shelves, or none (about 12,400 are on none). The
rules were tuned by reading samples of each shelf; `shared/test-vectors/shelves.json` fixes the edge cases
(muesli bars are not muesli, chocolate-chip cookies are not chips, cooking oils tagged as spices stay off the
spice shelf). Reload after editing; the load prints per-shelf counts.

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
| 5 | Additives recognised: 354 generated from OFF's additives taxonomy, in 11 class groups (see Additives) | 103,515 | 82,362 (79.6 %) | 2,896 / 5,057 |

Target: 65 % (lowered from 85 %). Until round 4 about 12,000 unrecognised entries were additive codes (e330,
INS 471); round 5 recognises them. The rest of the gap is a long tail: no remaining food ingredient text
appears in more than about 20 products, and the most common leftovers are fragments of flavouring
declarations ("Natural", "Substances") and compound names ("Protein Blend"). Products tagged for India also include some cosmetics (aqua, phenoxyethanol);
they stay "partial" and are never recommended.

Complete labels per shelf (products on the shelf; complete labels before and after round 5, same shelf rules):

| Shelf | Products | Complete before | Complete after |
|---|---:|---:|---:|
| Breakfast cereals | 395 | 64 | 93 |
| Muesli and granola | 146 | 8 | 17 |
| Oats | 177 | 47 | 50 |
| Protein bars | 99 | 6 | 7 |
| Snack and nut bars | 110 | 24 | 28 |
| Biscuits and cookies | 1,222 | 45 | 83 |
| Namkeen | 472 | 39 | 54 |
| Chips and crisps | 611 | 63 | 107 |
| Instant noodles and pasta | 334 | 9 | 23 |
| Chocolates | 390 | 43 | 70 |
| Spreads and nut butters | 458 | 95 | 136 |
| Juices and soft drinks | 576 | 29 | 113 |
| Milk drinks, lassi and buttermilk | 315 | 28 | 48 |
| Tea and coffee | 641 | 140 | 145 |
| Flours and atta | 451 | 96 | 100 |
| Pulses and dals | 351 | 91 | 93 |
| Breads and rusks | 518 | 26 | 58 |
| Sauces and ketchup | 574 | 23 | 98 |
| Pickles | 269 | 3 | 14 |
| Spices and masalas | 886 | 131 | 149 |
| Oils and ghee | 547 | 142 | 161 |
| Nuts, seeds and dried fruit | 894 | 268 | 291 |
| Ice creams and frozen desserts | 375 | 3 | 24 |

Protein bars barely moved: 59 of the 99 have no ingredient list at all, and the partial ones mostly stop at
compound entries ("Protein Blend", "Brown Rice Crispy", "Dark Compound No Added Sugar").

Diet "yes" counts after round 5: vegetarian 2,712 (was 2,071), vegan 1,970 (was 1,582). Pack marks: 5,974
vegetarian, 104 non-vegetarian, 224 vegan.

### Spot-check: additives and diets (round 5)

- **Fewer additives:** all 5,455 products that pass the preset (excluding artificial colours, artificial
  sweeteners, preservatives and flavour enhancers) were fetched from the API; none lists a recognised member
  of those groups.
- **Diet origin:** no product that is vegetarian or eggetarian "yes" contains an additive whose vegetarian
  origin is "no" (E120, E904); no vegan "yes" contains one whose vegan origin is "no" (also E901, E913).
- **Hand check:** 20 complete labels that contain an additive, drawn at random with a fixed seed, were read
  against their label text. Every entry resolved to the right term; diet answers followed the rules (for
  example, nachos with E627/E631 and no pack mark are vegetarian "unknown"; bread with E471 and the green dot
  is vegetarian "yes", vegan "unknown"; granola with honey is not vegan).
- **Judgement call:** four green-dot products contain shellac (E904) or carmine (E120), so they show "Not
  vegetarian" next to "Vegetarian mark on pack". Shellac is treated as not vegetarian, as in OFF.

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
