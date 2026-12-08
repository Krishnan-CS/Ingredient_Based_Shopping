# product-catalog Specification

## Purpose

Defines the product data the app works with: product identity, ordered ingredient lists, nutrition facts and retailer-agnostic offers. It also covers the bundled sample catalog, the canonical ingredient vocabulary, and the source boundary that future retailer integrations plug into.

## Requirements

### Requirement: Product record
Each product in the catalog SHALL have a unique stable identifier, name, brand, category, net quantity with unit (g, ml, or pieces), an ordered list of ingredients as printed on the label, nutrition facts, and zero or more offers. A product MAY have a barcode (GTIN) and provenance (the data source, a link to the source record, and when it was fetched). Products SHALL be valid only when they have at least one ingredient.

#### Scenario: Provenance kept
- **WHEN** a product was imported from Open Food Facts
- **THEN** its record keeps its barcode, a link to its Open Food Facts page, and the date it was fetched

#### Scenario: Valid product loads
- **WHEN** the catalog contains a product with an id, name, brand, category, net quantity, one or more ingredients, and nutrition facts
- **THEN** the product is available to search and browse

#### Scenario: Product without ingredients is rejected
- **WHEN** catalog data contains a product with an empty ingredient list
- **THEN** catalog validation reports an error naming that product id, and the product is not shown

#### Scenario: Duplicate product id is rejected
- **WHEN** two products in the catalog share the same id
- **THEN** catalog validation reports an error naming the duplicated id

### Requirement: Ingredient entries keep label text and canonical identity
Each ingredient entry SHALL keep the original label text for display and resolve to exactly one canonical ingredient. An ingredient entry MAY have sub-ingredients (e.g. "Chocolate (sugar, cocoa butter, milk solids)"), and these SHALL follow the same rules.

#### Scenario: Label text preserved
- **WHEN** a product lists "Refined Wheat Flour (Maida)"
- **THEN** the product detail shows "Refined Wheat Flour (Maida)" and the entry resolves to the canonical ingredient "refined wheat flour"

#### Scenario: Sub-ingredients are part of the product's composition
- **WHEN** a product lists "Chocolate (sugar, cocoa butter, milk solids)"
- **THEN** the product is treated as containing chocolate, sugar, cocoa butter, and milk solids

### Requirement: Canonical ingredient vocabulary with synonyms
The catalog SHALL define a vocabulary of canonical ingredients. Each one SHALL have a display name and zero or more synonyms. Resolving a name to a canonical ingredient SHALL ignore case, surrounding whitespace, and punctuation differences. Every synonym SHALL map to exactly one canonical ingredient.

#### Scenario: Synonym resolves to canonical ingredient
- **WHEN** a name "Maida" is resolved
- **THEN** it resolves to the canonical ingredient "refined wheat flour"

#### Scenario: Case and spacing are ignored
- **WHEN** the names "  PALM OIL ", "palm oil", and "Palm-Oil" are resolved
- **THEN** all three resolve to the same canonical ingredient

#### Scenario: Ambiguous synonym is rejected
- **WHEN** the vocabulary maps the same synonym to two different canonical ingredients
- **THEN** catalog validation reports an error naming that synonym

#### Scenario: Unresolvable label ingredient is reported
- **WHEN** a product's ingredient text matches no canonical ingredient or synonym
- **THEN** catalog validation reports an error naming the product id and the unresolved text

### Requirement: Ingredient groups
The vocabulary SHALL support named ingredient groups (for example "Added sugars", "Palm oil and derivatives", "Milk and dairy") that each contain one or more canonical ingredients. A product SHALL count as containing a group when it contains any member of that group.

#### Scenario: Group membership
- **WHEN** a product contains "jaggery" and the group "Added sugars" includes jaggery
- **THEN** the product is treated as containing "Added sugars"

### Requirement: Nutrition facts
Each product SHALL have nutrition facts for a stated reference amount (per 100 g or per 100 ml). The facts SHALL include energy (kcal), protein (g), carbohydrate (g), total sugars (g), total fat (g), saturated fat (g), and sodium (mg). They MAY include added sugars (g), trans fat (g), dietary fibre (g), and cholesterol (mg). A nutrient missing from the label SHALL be recorded as unknown, not zero.

#### Scenario: Required nutrients present
- **WHEN** a product's nutrition facts include energy, protein, carbohydrate, total sugars, total fat, saturated fat, and sodium
- **THEN** the product passes nutrition validation

#### Scenario: Optional nutrient unknown
- **WHEN** a product's label does not state dietary fibre
- **THEN** the product's dietary fibre is recorded as unknown and is distinguishable from 0 g

#### Scenario: Missing required nutrient rejected
- **WHEN** a product's nutrition facts omit sodium
- **THEN** catalog validation reports an error naming the product id and the missing nutrient

### Requirement: Retailer-agnostic offers
A product SHALL have zero or more offers. Each offer SHALL identify its source (e.g. "sample", later "instamart" or "amazon") and give its price in INR. It MAY also give an MRP, a product URL, an availability flag, and the time it was last updated. Product identity, ingredients, and nutrition SHALL NOT depend on any offer.

#### Scenario: Single offer
- **WHEN** a product has a single offer with source "instamart" and price ₹40
- **THEN** the product shows ₹40 as its price

#### Scenario: Product without offers
- **WHEN** a product has no offers
- **THEN** the product can still be searched and browsed, and its price is shown as unavailable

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
