## ADDED Requirements

### Requirement: Navigation between pages
The interface SHALL provide navigation to Browse, Ask and Your preferences on every page, and SHALL show which page is current. Until AI search is available, Ask SHALL show a page saying it is coming soon, with a link back to Browse.

#### Scenario: Navigate to Browse
- **WHEN** the user is on Your preferences and chooses Browse
- **THEN** the browse page opens with the filters from the URL, if any

### Requirement: Shelf grid on the browse page
When no shelf is chosen, the browse page SHALL show the shelves with their product counts. Choosing a shelf SHALL limit the results to it and show the shelf as a removable chip with the other filters. Removing the chip SHALL return to the whole catalog and keep the other filters.

#### Scenario: Choose a shelf
- **WHEN** the user chooses "Muesli and granola"
- **THEN** only products on that shelf are listed, and a "Muesli and granola" chip appears with the filters

#### Scenario: Remove the shelf
- **WHEN** a shelf chip and an excluded "Palm oil" are active, and the user removes the shelf chip
- **THEN** the results cover the whole catalog, still excluding palm oil

### Requirement: Quick exclusion and nutrient controls
The filter area SHALL show the quick exclusions and the "Fewer additives" preset as on/off controls whose state is announced to assistive technology. It SHALL provide a "Nutrition" section with the nutrient presets and custom values. Each active nutrient threshold SHALL appear as a removable chip.

#### Scenario: Nutrient chip
- **WHEN** the user picks "Protein 10 g or more"
- **THEN** a "Protein ≥ 10 g" chip appears with the filters and the results update

### Requirement: Products left out for missing nutrition
When nutrient thresholds are active, the results header SHALL say how many products were left out only because their labels don't state a filtered nutrient.

#### Scenario: Left-out note
- **WHEN** a sodium threshold leaves out 12 products whose labels don't state sodium
- **THEN** the results header says that 12 products were left out because their labels don't state sodium
