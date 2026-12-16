# ingredient-search Specification

## Purpose

Lets users find products by building an include list (must contain all) and an exclude list (must contain none) of ingredients or ingredient groups. It also defines the matching semantics, the ingredient suggestions, and how a search is kept in the URL so it can be shared.

## Requirements

### Requirement: Include and exclude filtering
The system SHALL filter the catalog using two user-built lists of ingredient terms, where each term is a canonical ingredient or an ingredient group. A product SHALL match when it contains every term in the include list and none of the terms in the exclude list. Containment SHALL take sub-ingredients and group membership into account. Containment SHALL be judged only on recognised ingredients. As a result:
- A product with label status "missing" SHALL NOT match when either list is non-empty.
- A product with label status "partial" SHALL match an exclude list only when none of the excluded terms is among its recognised ingredients, and SHALL then be marked as having unrecognised ingredients.
- A product SHALL also fail an exclude list when any excluded term, or a synonym of it, appears as a whole word in the text of its unrecognised entries.

#### Scenario: No filters
- **WHEN** both the include and exclude lists are empty
- **THEN** every product in the catalog is in the results, whatever its label status

#### Scenario: Include requires all terms
- **WHEN** the include list is ["oats", "almonds"]
- **THEN** results contain only products that contain both oats and almonds

#### Scenario: Exclude removes any product containing a term
- **WHEN** the exclude list is ["palm oil", "refined wheat flour"]
- **THEN** no product in the results contains palm oil or refined wheat flour

#### Scenario: Include and exclude combined
- **WHEN** the include list is ["millets"] and the exclude list is ["Added sugars"]
- **THEN** results contain only products that contain millets and contain no member of the "Added sugars" group

#### Scenario: Excluded ingredient inside a sub-ingredient
- **WHEN** the exclude list is ["milk solids"] and a product lists "Chocolate (sugar, cocoa butter, milk solids)"
- **THEN** that product is not in the results

#### Scenario: Synonym in label still excluded
- **WHEN** the exclude list is ["refined wheat flour"] and a product's label lists "Maida"
- **THEN** that product is not in the results

#### Scenario: No matches
- **WHEN** no product satisfies the include and exclude lists
- **THEN** the results are empty and the user is told that no products match

#### Scenario: Missing label never matches a filter
- **WHEN** the exclude list is ["palm oil"] and a product has no ingredient list
- **THEN** that product is not in the results

#### Scenario: Partial label marked
- **WHEN** the exclude list is ["palm oil"] and a product's recognised ingredients contain no palm oil but one entry is unrecognised
- **THEN** the product is in the results and is marked as having unrecognised ingredients

#### Scenario: Excluded name inside unrecognised text
- **WHEN** the exclude list is ["palm oil"] and a product's unrecognised entry reads "fractionated palm oil blend"
- **THEN** that product is not in the results

### Requirement: Terms cannot be in both lists
A term SHALL NOT be in both the include and exclude lists at once. Adding a term to one list SHALL remove it from the other.

#### Scenario: Moving a term between lists
- **WHEN** "sugar" is in the include list and the user adds "sugar" to the exclude list
- **THEN** "sugar" is in the exclude list and no longer in the include list

#### Scenario: Duplicate term ignored
- **WHEN** "palm oil" is already in the exclude list and the user adds "palm oil" to the exclude list again
- **THEN** the exclude list contains "palm oil" once

### Requirement: Ingredient suggestions
As the user types, the system SHALL suggest matching canonical ingredients and ingredient groups. Suggestions SHALL match on display names and synonyms, ignore case, and match from the start of any word. Only suggested terms SHALL be addable to the lists. Free text that resolves to no known term SHALL NOT be added.

#### Scenario: Suggest by synonym
- **WHEN** the user types "maid"
- **THEN** "Refined wheat flour" appears in the suggestions

#### Scenario: Groups appear in suggestions
- **WHEN** the user types "sug"
- **THEN** both the ingredient "Sugar" and the group "Added sugars" appear in the suggestions, and they are visibly distinguishable

#### Scenario: Unknown term
- **WHEN** the user types "unobtainium"
- **THEN** no suggestions appear, the user is told no matching ingredient was found, and nothing is added to either list

#### Scenario: Already-selected terms
- **WHEN** "palm oil" is in the exclude list and the user types "palm"
- **THEN** the "Palm oil" suggestion shows that it is already excluded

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

### Requirement: Only fully recognised labels
The user SHALL be able to limit results to products whose label status is "complete". This option SHALL be off by default and SHALL be kept in the page URL along with the include and exclude lists.

#### Scenario: Hide partial labels
- **WHEN** the exclude list is ["palm oil"] and the user turns on "Only fully recognised labels"
- **THEN** no product with label status "partial" or "missing" is in the results

#### Scenario: Option restored from URL
- **WHEN** the user opens a URL that encodes the option as on
- **THEN** the option is shown as on and the results honour it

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
The interface SHALL offer a curated set of common exclusions that the user can switch on and off with one action: palm oil, added sugars, refined flour, hydrogenated fats, artificial colours, artificial sweeteners, flavour enhancers and preservatives. Each SHALL show its ingredient name with a "?" beside it that reveals a one-line reason it is commonly avoided on hover, keyboard focus or tap. Switching one on SHALL add its term or group to the exclude list, and switching it off SHALL remove it. It SHALL show as on whenever its term is in the exclude list, however it got there.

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
