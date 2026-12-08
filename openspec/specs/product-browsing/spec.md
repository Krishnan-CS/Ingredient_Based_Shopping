# product-browsing Specification

## Purpose

Defines the mobile-first interface for building ingredient filters, scanning matching products, and inspecting a product's ingredients and nutrition, so users can make better purchase choices on a phone.

## Requirements

### Requirement: Mobile-first layout
The interface SHALL be usable on viewports from 320 px wide upward with no horizontal page scrolling. Interactive controls SHALL have touch targets of at least 44 × 44 CSS px. On wider viewports the layout SHALL use the extra space without hiding any functionality.

#### Scenario: Small phone
- **WHEN** the app is viewed at 320 px viewport width
- **THEN** all filter controls, results, and product details are reachable without horizontal scrolling

#### Scenario: Desktop
- **WHEN** the app is viewed at 1280 px viewport width
- **THEN** all functionality available on mobile is available, and results may show in more than one column

### Requirement: Filter builder
The interface SHALL provide an ingredient input with suggestions and a clear way to add a suggested term to either the include list or the exclude list. Selected terms SHALL appear as removable chips grouped under "Include" and "Exclude", and the two groups SHALL be visually distinct.

#### Scenario: Add to exclude from suggestion
- **WHEN** the user types "palm", picks "Palm oil", and chooses Exclude
- **THEN** a "Palm oil" chip appears under Exclude and the results update

#### Scenario: Remove chip
- **WHEN** the user activates the remove control on a chip
- **THEN** the chip disappears and the results update

### Requirement: Results list
The interface SHALL show the number of matching products and a list of matching products. Each result SHALL show the product name, brand, net quantity, and price (or "price unavailable"). When the exclude list is not empty, each result SHALL show that its label lists none of the excluded terms, worded so it does not read as a guarantee (for example "No palm oil listed"). Results SHALL update as soon as filters change, without a page reload.

#### Scenario: Result count
- **WHEN** 7 products match the current filters
- **THEN** the interface shows "7 products" (or an equivalent count) above the results

#### Scenario: Free-of indicator
- **WHEN** the exclude list is ["palm oil"]
- **THEN** each result shows "No palm oil listed" (or equivalent wording that refers to the label)

#### Scenario: Empty results guidance
- **WHEN** no products match
- **THEN** the interface shows an empty state that names the active filters and offers to clear all filters

### Requirement: Product detail
Selecting a result SHALL open a product detail view with name, brand, category, net quantity, offers, the full ingredient list in label order (including sub-ingredients), and a nutrition table. Ingredients matching an included term SHALL be highlighted. The detail view SHALL have its own URL, and going back SHALL return to the results with the filters unchanged.

#### Scenario: Open detail
- **WHEN** the user selects a product in the results
- **THEN** the product detail view shows its ingredients in label order and its nutrition table

#### Scenario: Included ingredients highlighted
- **WHEN** the include list is ["oats"] and the user opens a product containing oats
- **THEN** the oats entry in the ingredient list is visibly highlighted

#### Scenario: Back to results
- **WHEN** the user goes back from a product detail view
- **THEN** the results view shows the same filters and results as before

#### Scenario: Direct link to unknown product
- **WHEN** the user opens a detail URL for a product id that does not exist
- **THEN** the interface shows a "product not found" message with a link back to search

### Requirement: Nutrition table
The nutrition table SHALL state its reference amount (per 100 g or per 100 ml) and list each nutrient with its unit. Unknown nutrients SHALL be shown as "—" (not 0).

#### Scenario: Reference amount shown
- **WHEN** the user views a beverage measured per 100 ml
- **THEN** the nutrition table header says "per 100 ml"

#### Scenario: Unknown nutrient
- **WHEN** a product's dietary fibre is unknown
- **THEN** the dietary fibre row shows "—"

### Requirement: Data disclaimer and attribution
Every view SHALL show a footer stating that product data is sample data that may not match current packs, and crediting Open Food Facts with a link and its licence (ODbL).

#### Scenario: Footer credit
- **WHEN** the user views the results or a product detail
- **THEN** the footer shows the sample-data disclaimer and a link crediting Open Food Facts

### Requirement: Accessibility basics
All interactive elements SHALL be operable by keyboard and SHALL have accessible names. Include and exclude chips SHALL tell the two apart by text or icon as well as by color. The result count SHALL be announced to assistive technology when it changes.

#### Scenario: Keyboard-only filter building
- **WHEN** a keyboard-only user types an ingredient, moves through the suggestions with arrow keys, and presses Enter
- **THEN** the term can be added to the include or exclude list without a pointer device

#### Scenario: Not color alone
- **WHEN** the include and exclude chips are viewed in grayscale
- **THEN** the user can still tell which list each chip belongs to

### Requirement: Loading and unavailable states
While products or the vocabulary are being loaded, the interface SHALL show a loading indicator in place of the results. When the catalog service cannot be reached or returns an error, the interface SHALL say that products could not be loaded, SHALL keep the user's current filters, and SHALL offer a way to try again. The interface SHALL NOT show an empty result list as if no products matched when loading failed.

#### Scenario: Slow response
- **WHEN** results take time to arrive after the user changes a filter
- **THEN** the interface shows that results are loading, and the filter chips stay usable

#### Scenario: Service down
- **WHEN** the catalog service is unreachable
- **THEN** the interface shows a "couldn't load products" message with a retry control, and the filter chips remain as they were

#### Scenario: Retry after recovery
- **WHEN** the service comes back and the user activates retry
- **THEN** the results for the current filters are shown

#### Scenario: Out-of-order responses
- **WHEN** the user changes filters twice quickly and the first response arrives after the second
- **THEN** the interface shows the results for the latest filters only
