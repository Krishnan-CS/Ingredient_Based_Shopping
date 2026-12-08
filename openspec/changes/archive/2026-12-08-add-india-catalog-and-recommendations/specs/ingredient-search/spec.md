## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Only fully recognised labels
The user SHALL be able to limit results to products whose label status is "complete". This option SHALL be off by default and SHALL be kept in the page URL along with the include and exclude lists.

#### Scenario: Hide partial labels
- **WHEN** the exclude list is ["palm oil"] and the user turns on "Only fully recognised labels"
- **THEN** no product with label status "partial" or "missing" is in the results

#### Scenario: Option restored from URL
- **WHEN** the user opens a URL that encodes the option as on
- **THEN** the option is shown as on and the results honour it
