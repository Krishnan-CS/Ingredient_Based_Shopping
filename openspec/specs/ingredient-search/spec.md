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
The current include and exclude lists SHALL be reflected in the page URL. Opening a URL that contains filter state SHALL restore those lists and their results. Terms in a URL that resolve to no known ingredient or group SHALL be ignored and SHALL NOT cause an error.

#### Scenario: URL updates with filters
- **WHEN** the user excludes "palm oil"
- **THEN** the page URL changes to encode "palm oil" as excluded, without a full page reload

#### Scenario: Restore from URL
- **WHEN** the user opens a URL encoding include ["oats"] and exclude ["Added sugars"]
- **THEN** the include list shows "Oats", the exclude list shows "Added sugars", and the results are filtered accordingly

#### Scenario: Unknown term in URL
- **WHEN** the user opens a URL that excludes "palm oil" and an unknown term "xyz"
- **THEN** only "palm oil" is applied, and the page loads normally

### Requirement: Clear filters
The user SHALL be able to remove a single term from either list, and to clear both lists at once.

#### Scenario: Remove one term
- **WHEN** the exclude list is ["palm oil", "sugar"] and the user removes "sugar"
- **THEN** the exclude list is ["palm oil"] and the results update

#### Scenario: Clear all
- **WHEN** the user chooses to clear all filters
- **THEN** both lists are empty and every product is in the results

### Requirement: Only fully recognised labels
The user SHALL be able to limit results to products whose label status is "complete". This option SHALL be off by default and SHALL be kept in the page URL along with the include and exclude lists.

#### Scenario: Hide partial labels
- **WHEN** the exclude list is ["palm oil"] and the user turns on "Only fully recognised labels"
- **THEN** no product with label status "partial" or "missing" is in the results

#### Scenario: Option restored from URL
- **WHEN** the user opens a URL that encodes the option as on
- **THEN** the option is shown as on and the results honour it
