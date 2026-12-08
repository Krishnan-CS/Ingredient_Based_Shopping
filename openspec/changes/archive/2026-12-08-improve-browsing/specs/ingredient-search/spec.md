## MODIFIED Requirements

### Requirement: Shareable filter state in the URL
The current filters SHALL be reflected in the page URL: the include and exclude lists, the shelf, the nutrient thresholds, and the "Only fully recognised labels" option. Opening a URL that contains filter state SHALL restore those filters and their results. Terms, shelves or nutrient settings in a URL that are not known or not valid SHALL be ignored and SHALL NOT cause an error.

#### Scenario: URL updates with filters
- **WHEN** the user excludes "palm oil"
- **THEN** the page URL changes to encode "palm oil" as excluded, without a full page reload

#### Scenario: Restore from URL
- **WHEN** the user opens a URL encoding include ["oats"] and exclude ["Added sugars"]
- **THEN** the include list shows "Oats", the exclude list shows "Added sugars", and the results are filtered accordingly

#### Scenario: Unknown term in URL
- **WHEN** the user opens a URL that excludes "palm oil" and an unknown term "xyz"
- **THEN** only "palm oil" is applied, and the page loads normally

#### Scenario: Shelf and nutrients restored from URL
- **WHEN** the user opens a URL encoding the "Muesli and granola" shelf and protein of at least 10 g
- **THEN** the shelf and the protein threshold are shown as active and the results honour both

#### Scenario: Invalid nutrient value in URL
- **WHEN** the user opens a URL with a protein minimum of "abc"
- **THEN** no protein threshold is applied, and the page loads normally

### Requirement: Clear filters
The user SHALL be able to remove a single term from either list, remove the shelf, remove a single nutrient threshold, and clear all filters at once. Clearing all filters SHALL empty both lists and remove the shelf and every nutrient threshold.

#### Scenario: Remove one term
- **WHEN** the exclude list is ["palm oil", "sugar"] and the user removes "sugar"
- **THEN** the exclude list is ["palm oil"] and the results update

#### Scenario: Clear all
- **WHEN** the user has a shelf, two excluded terms and a sodium threshold, and chooses to clear all filters
- **THEN** both lists are empty, no shelf or nutrient threshold is active, and every product is in the results

## ADDED Requirements

### Requirement: Nutrient thresholds
The user SHALL be able to filter by a minimum for protein or fibre, and by a maximum for total sugars, added sugars, sodium or saturated fat, each per 100 g (or per 100 ml for products measured by volume). Several thresholds SHALL combine: a product must meet all of them. A product whose label does not state a filtered nutrient SHALL NOT pass that threshold. Thresholds SHALL combine with the include and exclude lists and the shelf. The same thresholds SHALL give the same results in the API and in the browser.

#### Scenario: Protein minimum
- **WHEN** the user sets protein to at least 10 g
- **THEN** every result states at least 10 g of protein per 100 g or 100 ml

#### Scenario: Unknown nutrient does not pass
- **WHEN** the user sets sodium to at most 120 mg and a product's label does not state sodium
- **THEN** that product is not in the results

#### Scenario: Thresholds combine
- **WHEN** the user sets protein to at least 10 g and total sugars to at most 5 g
- **THEN** every result meets both

### Requirement: Nutrient presets
The interface SHALL offer named presets that set a threshold in one step. At least: "Protein 10 g or more", "Fibre 6 g or more", "Sugar 5 g or less", "Sodium 120 mg or less" and "Saturated fat 1.5 g or less". The user SHALL also be able to enter a custom value for each nutrient.

#### Scenario: Preset
- **WHEN** the user picks "Sodium 120 mg or less"
- **THEN** the sodium maximum is 120 mg and the results update

### Requirement: Quick exclusions
The interface SHALL offer a curated set of common exclusions that the user can switch on and off with one action: palm oil, added sugars, refined flour, hydrogenated fats, artificial colours, artificial sweeteners, flavour enhancers and preservatives. Each SHALL show a one-line reason it is commonly avoided. Switching one on SHALL add its term or group to the exclude list, and switching it off SHALL remove it. It SHALL show as on whenever its term is in the exclude list, however it got there.

#### Scenario: Switch on
- **WHEN** the user switches on "Palm oil"
- **THEN** the palm oil group is in the exclude list and the results update

#### Scenario: Reflects the exclude list
- **WHEN** the user excluded "Added sugars" through the ingredient search
- **THEN** the "Added sugars" quick exclusion shows as on

### Requirement: Fewer additives preset
The interface SHALL offer a "Fewer additives" preset that excludes the artificial colours, artificial sweeteners, preservatives and flavour enhancers groups in one action. It SHALL be described by what it excludes and SHALL NOT be called "clean" or imply the product is additive-free.

#### Scenario: Preset adds four groups
- **WHEN** the user switches on "Fewer additives"
- **THEN** the exclude list contains artificial colours, artificial sweeteners, preservatives and flavour enhancers

#### Scenario: Other additives still allowed
- **WHEN** "Fewer additives" is on and a product contains only the emulsifier E322 among additives
- **THEN** the product can still be in the results
