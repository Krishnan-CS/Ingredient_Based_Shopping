## ADDED Requirements

### Requirement: Shelf and nutrient filters in search
Product search SHALL accept a shelf id and nutrient thresholds (protein and fibre minimums; total sugars, added sugars, sodium and saturated fat maximums, per 100 g or 100 ml), with the same rules as the ingredient-search capability. They SHALL apply to plain search, to the recommended order, and to counts of products left out. Unknown shelf ids SHALL be ignored and listed in the response. A threshold that is not a non-negative number SHALL be rejected with a validation error naming the parameter. The response SHALL report how many products were left out only because a filtered nutrient was not stated.

#### Scenario: Shelf and nutrient via API
- **WHEN** a client requests products on the `protein-bars` shelf with protein of at least 10 g
- **THEN** every returned product is on that shelf and states at least 10 g of protein

#### Scenario: Missing-nutrition count
- **WHEN** 40 products on a shelf pass every other filter and 12 of them do not state sodium, and the client sets sodium to at most 120 mg
- **THEN** the response reports 12 products left out for missing nutrition

#### Scenario: Invalid threshold
- **WHEN** a client sends a sodium maximum of -5
- **THEN** the response is a validation error naming the sodium parameter

### Requirement: Shelves endpoint
The API SHALL list the shelves with their id, display name, product count and complete-label count, in the curated order.

#### Scenario: List shelves
- **WHEN** a client requests the shelves
- **THEN** the response lists every shelf with its id, name, product count and complete-label count
