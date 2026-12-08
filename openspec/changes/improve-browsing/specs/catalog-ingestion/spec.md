## ADDED Requirements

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
