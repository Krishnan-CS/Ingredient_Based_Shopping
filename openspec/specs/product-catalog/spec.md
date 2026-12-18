# product-catalog Specification

## Purpose

Defines the product data the app works with: product identity, ordered ingredient lists, nutrition facts and retailer-agnostic offers. It also covers the bundled sample catalog, the canonical ingredient vocabulary, and the source boundary that future retailer integrations plug into.

## Requirements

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

### Requirement: Ingredient groups
The vocabulary SHALL support named ingredient groups (for example "Added sugars", "Palm oil and derivatives", "Milk and dairy") that each contain one or more canonical ingredients. A product SHALL count as containing a group when it contains any member of that group.

#### Scenario: Group membership
- **WHEN** a product contains "jaggery" and the group "Added sugars" includes jaggery
- **THEN** the product is treated as containing "Added sugars"

#### Scenario: An ingredient that also counts as a plainer one
- **WHEN** a label lists "Hydrogenated palm oil", an ingredient in "Hydrogenated fats" that counts as palm oil
- **THEN** the product is treated as containing hydrogenated palm oil, palm oil, "Palm oil and derivatives" and "Hydrogenated fats", so excluding any of them filters it out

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

### Requirement: Label status
Every product SHALL have a label status derived from its ingredient entries: "complete" when it has at least one entry and every entry, including sub-ingredients, resolves to a canonical ingredient; "partial" when at least one entry is unrecognised; "missing" when it has no ingredient list. A flavour's name listed under a flavouring ("Flavours (Cola)"), when it is on a curated list of flavour names that neither contain an animal or allergen word nor name a dish usually made with milk, egg, nuts or wheat ("Kulfi", "Butterscotch"), SHALL count as known without being recognised. The status SHALL be recomputed whenever the vocabulary changes. Every product in the bundled sample catalog SHALL be "complete".

#### Scenario: Complete label
- **WHEN** every entry of a product resolves
- **THEN** its label status is "complete"

#### Scenario: Status improves after vocabulary growth
- **WHEN** a product is "partial" because of one unrecognised entry, and a synonym for that entry is added and the catalog is reloaded
- **THEN** its label status becomes "complete"

#### Scenario: Flavour name under a flavouring
- **WHEN** every entry resolves except "Cola", listed under "Artificial Flavouring Substances"
- **THEN** its label status is "complete"; "Almond", "Kesar badam" or "Kulfi" in the same place keeps it "partial"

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

A compound whose name is not a known ingredient but whose listed parts all are SHALL keep a diet "unknown", never "yes", when its name mentions something that diet rules out.

#### Scenario: Cheese named, not listed
- **WHEN** a complete label lists "Cheese Seasoning (Salt, Maltodextrin)" and nothing else rules out vegan
- **THEN** the product is "unknown" for vegan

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

### Requirement: Additives in the vocabulary
The vocabulary SHALL contain food additives as canonical ingredients. Each additive SHALL be resolvable by its E number, its INS number (with or without the "INS" prefix, and with sub-letters such as "500(ii)"), its common names, and its source taxonomy identifier. Additives SHALL belong to class groups (named so they don't clash with the class names on labels, for example "Emulsifier additives"): at least emulsifiers, raising agents, acidity regulators, antioxidants, preservatives, thickeners and stabilisers, flavour enhancers, artificial sweeteners, artificial colours, natural colours and glazing agents. A label that names only a class ("emulsifier") SHALL resolve to the class's general term, not to a specific additive.

#### Scenario: E number, INS number and name agree
- **WHEN** the names "E322", "INS 322" and "lecithin" are resolved
- **THEN** all three resolve to the same additive, which is in the emulsifier additives group

#### Scenario: Source-specific name keeps its source
- **WHEN** the name "soy lecithin" is resolved
- **THEN** it resolves to soy lecithin, which is in both the emulsifier additives group and the soy group

#### Scenario: Sub-numbered additive
- **WHEN** the names "E500ii", "INS 500(ii)" and "sodium bicarbonate" are resolved
- **THEN** all three resolve to the same additive, which is in the raising agent additives group

#### Scenario: Class name only
- **WHEN** a label lists "emulsifier" without a number
- **THEN** the entry resolves to the general emulsifier term and the product contains the emulsifier additives group

### Requirement: Additives of possibly animal origin
Each additive SHALL record, for each diet it could rule out, whether it rules that diet out always or only sometimes, based on its source origin. An additive that always rules a diet out SHALL make a product "no" for that diet. An additive that only sometimes rules a diet out (for example E471 mono- and diglycerides, which may come from animal fat) SHALL make a product "unknown" for that diet, never "yes", unless the label states a plant source for that entry or, for vegetarian and eggetarian only, the pack carries a vegetarian mark (see "Diet marks on the pack").

#### Scenario: Carmine is not vegetarian
- **WHEN** a product with a complete label contains E120 (carmine)
- **THEN** it is marked "no" for vegetarian, eggetarian, vegan and Jain

#### Scenario: Uncertain origin is unknown
- **WHEN** a product with a complete label contains E471 and nothing else that rules out vegan
- **THEN** it is marked "unknown" for vegan

#### Scenario: Stated plant source
- **WHEN** a product with a complete label contains "E471 (from vegetable oil)" and nothing else that rules out vegan
- **THEN** that entry does not stop the product from being "yes" for vegan

#### Scenario: Vegetarian mark resolves uncertain additives
- **WHEN** a product with a complete label contains E471, nothing in it rules out vegetarian, and its pack carries the FSSAI green dot
- **THEN** it is marked "yes" for vegetarian and eggetarian, and "unknown" for vegan

A food whose recipe or source varies (chocolate, which may contain milk; noodles, which may contain egg; taurine, which may be animal-derived) SHALL record the same kind of origin. It SHALL count only when the label lists no parts for that entry: when it does, the parts decide. A plant word in its name SHALL NOT clear it.

#### Scenario: Chocolate without its parts
- **WHEN** a product with a complete label lists "Chocolate" with no parts and nothing else that rules out vegan
- **THEN** it is marked "unknown" for vegan

#### Scenario: Chocolate with its parts
- **WHEN** a product with a complete label lists "Dark Chocolate (Sugar, Cocoa Solids)" and nothing else that rules out vegan
- **THEN** that entry does not stop the product from being "yes" for vegan

### Requirement: Diet marks on the pack
A product SHALL record the diet marks its source reports for the pack: the Indian vegetarian mark (green dot), the non-vegetarian mark (brown dot), and vegetarian or vegan labels. A vegetarian mark SHALL count as the manufacturer's declaration that ingredients of uncertain origin are not animal-derived, for vegetarian and eggetarian only. It SHALL NOT override an ingredient that always rules a diet out, and SHALL NOT make a product with an incomplete label "yes". A non-vegetarian mark SHALL make the product "no" for vegetarian, eggetarian, vegan and Jain, whatever its ingredients. The product detail SHALL show a recorded mark (for example "Vegetarian mark on pack").

#### Scenario: Brown dot
- **WHEN** a product's pack carries the non-vegetarian mark and no recognised ingredient is animal-derived
- **THEN** it is marked "no" for vegetarian

#### Scenario: Mark does not override a definite ingredient
- **WHEN** a product carries the green dot but its label lists gelatin
- **THEN** it is marked "no" for vegetarian

#### Scenario: Mark does not complete a label
- **WHEN** a product carries the green dot and its label status is "partial"
- **THEN** it is not marked "yes" for vegetarian
