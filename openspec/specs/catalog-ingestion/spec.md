# catalog-ingestion Specification

## Purpose

Builds and refreshes the Indian-market catalog from the Open Food Facts bulk export: which products are taken, how they are mapped and curated, how snapshots and refreshes work, and how gaps in ingredient coverage are reported.

## Requirements

### Requirement: India extract from the bulk export
Ingestion SHALL read products from the Open Food Facts bulk export, not from its per-product or search APIs. It SHALL select products whose country tags include India and that are not marked obsolete. Products with no name in English or in the product's main language SHALL be skipped. Each skipped product SHALL be counted, with the reason.

#### Scenario: India filter
- **WHEN** the export contains a product tagged for India and one tagged only for France
- **THEN** only the India-tagged product is extracted

#### Scenario: Obsolete product skipped
- **WHEN** an India-tagged product is marked obsolete in the export
- **THEN** it is not extracted, and the summary counts it under "obsolete"

#### Scenario: Run summary
- **WHEN** ingestion finishes
- **THEN** it reports how many products were extracted, how many were skipped for each reason, and how many ended up complete, partial and missing

### Requirement: Dated snapshot of each extract
Each ingestion run SHALL keep the India extract as an unmodified, dated snapshot with the export's date and source URL. Loading into the database SHALL be possible from a stored snapshot alone, without downloading the export again.

#### Scenario: Reload from snapshot
- **WHEN** a developer loads the catalog from an existing snapshot with no network access
- **THEN** the load succeeds and gives the same catalog as the original run

### Requirement: Field mapping
Ingestion SHALL map each product's barcode, name, brand, quantity, ingredient list (with sub-ingredients and the source's ingredient taxonomy identifiers), nutrition per 100 g or 100 ml, allergens, traces, NOVA group, categories and popularity into the product record. Sodium SHALL be converted to milligrams. Values that are absent SHALL stay unknown. English text SHALL be preferred, falling back to the product's main language. A product with no name SHALL take its generic name ("Roasted Bengal gram") instead, and only one with neither SHALL be skipped.

#### Scenario: Sodium unit
- **WHEN** the export gives sodium as 0.4 g per 100 g
- **THEN** the product's sodium is 400 mg per 100 g

#### Scenario: Language fallback
- **WHEN** a product has ingredient text in Hindi only
- **THEN** the Hindi text is kept as the label text, and entries resolve wherever the source's taxonomy identifiers map to the vocabulary

### Requirement: Category mapping
Ingestion SHALL map each product's source categories to one of the app's categories through a curated mapping table, using the most specific mapped category. Products whose categories map to none SHALL get "Other".

#### Scenario: Specific category wins
- **WHEN** a product is tagged both "snacks" and "biscuits", and both are mapped
- **THEN** its category is the one mapped from "biscuits"

Products that are not food for people (cosmetics, toiletries, household goods, tobacco, pet food) SHALL get the category "Non-food", whatever food categories they also carry. A product SHALL also be "Non-food" when its ingredient list is a cosmetic's: it names an ingredient used only in cosmetics or toothpaste (such as phenoxyethanol or sodium lauryl sulfate), or two weaker cosmetic names together (such as "aqua" and "parfum").

#### Scenario: Shampoo tagged as food
- **WHEN** a product is tagged both "shampoos" and "plant-based foods"
- **THEN** its category is "Non-food"

#### Scenario: Water in a sauce
- **WHEN** a chilli sauce lists "Aqua" for water and no other cosmetic ingredient
- **THEN** its category comes from its tags as usual

### Requirement: Curated overrides survive refreshes
Hand-made corrections (to names, ingredient text, explicit ingredient ids, or categories) SHALL be kept in files keyed by barcode, and SHALL be applied over the source data on every load. A refresh SHALL NOT discard a correction. A correction whose barcode is no longer in the extract SHALL be reported, not applied.

#### Scenario: Correction re-applied
- **WHEN** a product's ingredient text was corrected from "lodised salt" to "Iodised salt" and the catalog is refreshed from a newer export
- **THEN** the product still shows "Iodised salt"

#### Scenario: Orphan correction reported
- **WHEN** a correction refers to a barcode that is not in the current extract
- **THEN** the run summary lists that barcode as an orphan correction

### Requirement: Idempotent refresh
Loading the same snapshot twice SHALL give the same catalog. A load from a newer snapshot SHALL add new products, update changed ones and remove products no longer in the extract, all in one step, so the catalog is never seen half-loaded. Preference profiles SHALL NOT be changed by any load.

#### Scenario: Product removed upstream
- **WHEN** a product present in the previous snapshot is absent from the new one
- **THEN** after the load it is no longer served

#### Scenario: Failed load keeps the old catalog
- **WHEN** a load fails part-way
- **THEN** the previously loaded catalog is still served unchanged

### Requirement: Ingredient coverage report
Ingestion SHALL produce a coverage report that lists every unrecognised ingredient text and unmapped taxonomy identifier, with how many products use each, sorted by that count. The report SHALL also give the share of ingredient entries recognised and the number of products in each label status. "Non-food" products SHALL be left out of these figures and counted separately.

#### Scenario: Most common gaps first
- **WHEN** "INS 471" is unrecognised in 900 products and "kokum" in 12
- **THEN** "INS 471" appears above "kokum" in the report, with its count

### Requirement: Attribution and licence
The catalog SHALL keep the Open Food Facts attribution and licence (ODbL) with every snapshot and in the data documentation. The application SHALL link to it.

#### Scenario: Snapshot carries licence
- **WHEN** a snapshot is inspected
- **THEN** its metadata names Open Food Facts as the source, the ODbL licence, the export URL and the export date

### Requirement: Shelf report on every load
Every catalog load SHALL report, for each shelf, the number of products assigned and how many of them have a complete label, alongside the ingredient coverage report.

#### Scenario: Load prints shelf counts
- **WHEN** the India catalog is loaded
- **THEN** the load output and the coverage report list each shelf with its product count and complete-label count

### Requirement: Pack diet marks extracted
The India extract SHALL include the source's label tags, and ingestion SHALL map the diet marks among them (Indian vegetarian and non-vegetarian marks, vegetarian and vegan labels) into the product record. Other label tags MAY be ignored.

#### Scenario: Green dot imported
- **WHEN** a product in the export is tagged with the Indian vegetarian mark
- **THEN** the loaded product records a vegetarian mark
