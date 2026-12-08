## MODIFIED Requirements

### Requirement: Product record
Each product in the catalog SHALL have a unique stable identifier, a name, a brand (or "Unknown brand" when the source gives none), a category (or "Other" when the source category maps to none of ours), a label status, nutrition facts (possibly incomplete), and zero or more offers. A product MAY have a net quantity with unit (g, ml, or pieces), an ordered list of ingredients as printed on the label, a barcode (GTIN), and provenance (the data source, a link to the source record, and when it was fetched). A product SHALL be valid only when it has an id and a name. A product with no ingredient list SHALL still be valid, with label status "missing".

#### Scenario: Provenance kept
- **WHEN** a product was imported from Open Food Facts
- **THEN** its record keeps its barcode, a link to its Open Food Facts page, and the date it was fetched

#### Scenario: Valid product loads
- **WHEN** the catalog contains a product with an id, name, brand, category, net quantity, one or more ingredients, and nutrition facts
- **THEN** the product is available to search and browse

#### Scenario: Product without ingredients is rejected
- **WHEN** catalog data contains a product with a name but no ingredient list
- **THEN** the product is no longer rejected: it is available to browse, and its label status is "missing"

#### Scenario: Product without a name is rejected
- **WHEN** catalog data contains a product with no name in any language
- **THEN** catalog validation reports an error naming that product id, and the product is not shown

#### Scenario: Duplicate product id is rejected
- **WHEN** two products in the catalog share the same id
- **THEN** catalog validation reports an error naming the duplicated id

### Requirement: Ingredient entries keep label text and canonical identity
Each ingredient entry SHALL keep the original label text for display. An entry SHALL resolve to exactly one canonical ingredient when its text or its source taxonomy identifier matches the vocabulary, and SHALL otherwise be kept as unrecognised, with its text, and never dropped. An ingredient entry MAY have sub-ingredients (e.g. "Chocolate (sugar, cocoa butter, milk solids)"), and these SHALL follow the same rules.

#### Scenario: Label text preserved
- **WHEN** a product lists "Refined Wheat Flour (Maida)"
- **THEN** the product detail shows "Refined Wheat Flour (Maida)" and the entry resolves to the canonical ingredient "refined wheat flour"

#### Scenario: Sub-ingredients are part of the product's composition
- **WHEN** a product lists "Chocolate (sugar, cocoa butter, milk solids)"
- **THEN** the product is treated as containing chocolate, sugar, cocoa butter, and milk solids

#### Scenario: Unrecognised entry kept
- **WHEN** a product lists "Emulsifier (INS 476)" and neither the text nor its taxonomy identifier matches the vocabulary
- **THEN** the entry is kept with its label text, marked unrecognised, and the product's label status is "partial"

#### Scenario: Resolved through the source taxonomy
- **WHEN** a product's entry text "Palmolein Oil" matches no synonym, but the source identifies it as a kind of palm oil that the vocabulary maps to "palm-oil"
- **THEN** the entry resolves to the canonical ingredient "palm oil"

### Requirement: Canonical ingredient vocabulary with synonyms
The catalog SHALL define a vocabulary of canonical ingredients. Each one SHALL have a display name and zero or more synonyms, and MAY have source taxonomy identifiers that map to it. Resolving a name to a canonical ingredient SHALL ignore case, surrounding whitespace, and punctuation differences. Every synonym and every taxonomy identifier SHALL map to exactly one canonical ingredient.

#### Scenario: Synonym resolves to canonical ingredient
- **WHEN** a name "Maida" is resolved
- **THEN** it resolves to the canonical ingredient "refined wheat flour"

#### Scenario: Case and spacing are ignored
- **WHEN** the names "  PALM OIL ", "palm oil", and "Palm-Oil" are resolved
- **THEN** all three resolve to the same canonical ingredient

#### Scenario: Ambiguous synonym is rejected
- **WHEN** the vocabulary maps the same synonym to two different canonical ingredients
- **THEN** catalog validation reports an error naming that synonym

#### Scenario: Ambiguous taxonomy mapping is rejected
- **WHEN** the vocabulary maps the same source taxonomy identifier to two different canonical ingredients
- **THEN** catalog validation reports an error naming that identifier

#### Scenario: Unresolvable label ingredient is reported
- **WHEN** a product's ingredient text matches no canonical ingredient, synonym or taxonomy identifier
- **THEN** the coverage report lists that text with the number of products that use it, and the product is still loaded

### Requirement: Nutrition facts
Each product SHALL have nutrition facts for a stated reference amount (per 100 g or per 100 ml). The facts SHALL cover energy (kcal), protein (g), carbohydrate (g), total sugars (g), total fat (g), saturated fat (g), and sodium (mg), and MAY include added sugars (g), trans fat (g), dietary fibre (g), and cholesterol (mg). Any nutrient missing from the source SHALL be recorded as unknown, not zero. A product SHALL be marked as having complete nutrition only when all seven core nutrients are known.

#### Scenario: Required nutrients present
- **WHEN** a product's nutrition facts include energy, protein, carbohydrate, total sugars, total fat, saturated fat, and sodium
- **THEN** the product is marked as having complete nutrition

#### Scenario: Optional nutrient unknown
- **WHEN** a product's label does not state dietary fibre
- **THEN** the product's dietary fibre is recorded as unknown and is distinguishable from 0 g

#### Scenario: Missing required nutrient rejected
- **WHEN** a product's nutrition facts omit sodium
- **THEN** the product is no longer rejected: it is loaded, its sodium is unknown, and it is marked as having incomplete nutrition

## ADDED Requirements

### Requirement: Label status
Every product SHALL have a label status derived from its ingredient entries: "complete" when it has at least one entry and every entry, including sub-ingredients, resolves to a canonical ingredient; "partial" when at least one entry is unrecognised; "missing" when it has no ingredient list. The status SHALL be recomputed whenever the vocabulary changes. Every product in the bundled sample catalog SHALL be "complete".

#### Scenario: Complete label
- **WHEN** every entry of a product resolves
- **THEN** its label status is "complete"

#### Scenario: Status improves after vocabulary growth
- **WHEN** a product is "partial" because of one unrecognised entry, and a synonym for that entry is added and the catalog is reloaded
- **THEN** its label status becomes "complete"

### Requirement: Allergens and "may contain" information
A product SHALL record the allergens its source declares as present and, separately, the ones declared as possible traces ("may contain"). Both SHALL be expressed as canonical vocabulary terms when they map to one. Traces SHALL NOT be counted as part of the product's composition.

#### Scenario: Traces kept apart
- **WHEN** a product's source lists peanuts under "may contain" and not in its ingredients
- **THEN** the product records peanut as a trace, and an ingredient search excluding peanut does not treat peanut as an ingredient of the product

### Requirement: Diet compatibility
For each of the diets vegetarian, eggetarian, vegan and Jain, every product SHALL be marked "yes", "no" or "unknown". A product SHALL be "no" for a diet when its composition contains an ingredient that the diet rules out, whatever its label status. It SHALL be "yes" only when its label status is "complete" and nothing in its composition rules the diet out. In every other case it SHALL be "unknown". The rules are:
- **Vegetarian** rules out meat, fish and seafood, egg, and gelatin.
- **Eggetarian** rules out the vegetarian list except egg.
- **Vegan** rules out the vegetarian list plus dairy and honey.
- **Jain** rules out the vegetarian list plus root vegetables (such as onion, garlic, potato, carrot, ginger and beetroot) and honey.

The groups behind these rules SHALL be vocabulary groups, each with a rationale.

#### Scenario: Vegetarian product
- **WHEN** a product's label is complete and contains no meat, fish, egg or gelatin
- **THEN** it is marked "yes" for vegetarian

#### Scenario: Dairy rules out vegan
- **WHEN** a product contains milk solids
- **THEN** it is marked "no" for vegan, whether or not its label is complete

#### Scenario: Onion rules out Jain
- **WHEN** a product with a complete label contains onion powder
- **THEN** it is marked "no" for Jain and "yes" for vegetarian if nothing else rules that out

#### Scenario: Incomplete label is unknown
- **WHEN** a product's label is "partial" and none of its recognised ingredients rules out vegetarian
- **THEN** it is marked "unknown" for vegetarian

### Requirement: Processing level and popularity
A product MAY record its NOVA processing group (1 to 4) and a popularity measure from its source. Missing values SHALL be recorded as unknown.

#### Scenario: Unknown NOVA group
- **WHEN** the source gives no NOVA group for a product
- **THEN** the product's processing level is unknown, not 0

### Requirement: Indian market catalog
The application SHALL be able to serve a catalog of every Open Food Facts product tagged as sold in India that has a name, built by the catalog ingestion process. The bundled sample catalog SHALL remain available as the default for development and tests. Neither the running application nor the tests SHALL call Open Food Facts.

#### Scenario: India catalog loaded
- **WHEN** the India catalog has been ingested
- **THEN** the catalog API serves every product from the extract that has a name, each with a label status

#### Scenario: Sample still the default
- **WHEN** a developer starts a fresh stack without running the India import
- **THEN** the sample catalog is served
