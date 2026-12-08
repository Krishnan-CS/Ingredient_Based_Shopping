## MODIFIED Requirements

### Requirement: Bundled sample catalog
The application SHALL ship with a sample catalog of 25 to 40 packaged food products available in India, across at least five categories (for example biscuits, breakfast cereals, snacks, spreads, beverages, instant foods). The label data (ingredients and nutrition) SHALL come from Open Food Facts records, curated for errors, and the application SHALL credit Open Food Facts under its licence (ODbL). Fetching the data SHALL happen offline at authoring time; the running application SHALL NOT call Open Food Facts. The sample catalog SHALL be kept in the repository and loaded into the catalog database by the seed step, so a fresh environment serves it with no network access. The catalog SHALL include enough ingredient variety that common include/exclude searches (palm oil, added sugar, refined wheat flour, millets, milk) return some matching and some non-matching products. The sample catalog SHALL pass all catalog validation rules.

#### Scenario: Sample catalog is valid
- **WHEN** catalog validation runs against the bundled sample catalog
- **THEN** it reports no errors

#### Scenario: Sample catalog has provenance
- **WHEN** any product in the bundled sample catalog is inspected
- **THEN** it has a barcode and an Open Food Facts link

#### Scenario: Sample catalog supports meaningful exclusion
- **WHEN** the user excludes "palm oil"
- **THEN** at least one product matches and at least one product is filtered out

#### Scenario: Sample catalog served from the database
- **WHEN** the seed step has loaded the sample catalog into an empty database
- **THEN** the catalog API returns every sample product, and no request is made to Open Food Facts

### Requirement: Pluggable product source
The application SHALL load products through a source boundary that returns validated catalog data. The catalog API SHALL be the source the application uses when running, and the bundled sample catalog SHALL remain a second implementation, used by tests. Adding another source SHALL NOT require changes to ingredient search or product browsing behavior. Records that fail validation SHALL be reported and left out, never shown and never allowed to crash the application.

#### Scenario: Search works against any conforming source
- **WHEN** the application loads products from a source other than the sample catalog that returns data meeting the product record requirements
- **THEN** ingredient search and product browsing behave the same as with the sample catalog

#### Scenario: API and bundled source agree
- **WHEN** the same include and exclude lists are applied through the catalog API and through the bundled source, both holding the sample catalog
- **THEN** both return the same products

## ADDED Requirements

### Requirement: Catalog stored in the database
The catalog database SHALL be the system of record for products, ingredient entries, nutrition facts, offers and the ingredient vocabulary when the application runs. Each product's composition (its ingredient ids, including sub-ingredients, plus the groups they belong to) SHALL be computed when data is loaded, and SHALL be recomputed whenever the vocabulary changes. Catalog data SHALL be stored separately from user preference data, so that reloading the catalog never changes a profile.

#### Scenario: Composition stored at load time
- **WHEN** a product listing "Chocolate (sugar, cocoa butter, milk solids)" is loaded
- **THEN** its stored composition contains chocolate, sugar, cocoa butter, milk solids and the groups those belong to

#### Scenario: Vocabulary change recomputes composition
- **WHEN** a new synonym is added to the vocabulary and the catalog is reloaded
- **THEN** products whose labels use that synonym have the corresponding ingredient in their composition

#### Scenario: Catalog reload leaves profiles alone
- **WHEN** the catalog is reloaded
- **THEN** every preference profile is unchanged

### Requirement: Raw source snapshots kept
Data fetched from an external source SHALL be kept as an unmodified snapshot with its source and fetch date, separately from the cleaned catalog. The cleaned catalog SHALL be rebuildable from the snapshots and the curation files without contacting the source again.

#### Scenario: Rebuild without network
- **WHEN** the database is emptied and rebuilt with no network access
- **THEN** the catalog is restored from the stored snapshots and curation files
