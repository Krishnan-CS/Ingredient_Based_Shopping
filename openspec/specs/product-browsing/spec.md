# product-browsing Specification

## Purpose

Defines the mobile-first interface for building ingredient filters, scanning matching products, and inspecting a product's ingredients and nutrition, so users can make better purchase choices on a phone.

## Requirements

### Requirement: Mobile-first layout
The interface SHALL be usable on viewports from 320 px wide upward with no horizontal page scrolling. Interactive controls SHALL have touch targets of at least 44 × 44 CSS px. On wider viewports the layout SHALL use the extra space without hiding any functionality. From 960 px wide, the browse page SHALL show its filters (quick exclusions, nutrition and shelves) in a left column and the results in a right column.

#### Scenario: Small phone
- **WHEN** the app is viewed at 320 px viewport width
- **THEN** all filter controls, results, and product details are reachable without horizontal scrolling

#### Scenario: Desktop
- **WHEN** the app is viewed at 1280 px viewport width
- **THEN** all functionality available on mobile is available, the browse filters are in a left column beside the results, and results may show in more than one column

### Requirement: Filter builder
The interface SHALL provide an ingredient input with suggestions and a clear way to add a suggested term to either the include list or the exclude list. Selected terms SHALL appear as removable chips grouped under "Include" and "Exclude", and the two groups SHALL be visually distinct.

#### Scenario: Add to exclude from suggestion
- **WHEN** the user types "palm", picks "Palm oil", and chooses Exclude
- **THEN** a "Palm oil" chip appears under Exclude and the results update

#### Scenario: Remove chip
- **WHEN** the user activates the remove control on a chip
- **THEN** the chip disappears and the results update

### Requirement: Results list
The interface SHALL show the number of matching products and a list of matching products. Each result SHALL show the product name, brand, net quantity (when known), price (or "price unavailable"), and a badge when its label status is "partial" or "missing". When the exclude list is not empty, each result SHALL show that its label lists none of the excluded terms, worded so it does not read as a guarantee (for example "No palm oil listed"). For a "partial" label, the result SHALL also say that some ingredients were not recognised. Results SHALL update as soon as filters change, without a page reload. Results SHALL be shown in pages, with a control to show more, and the total count SHALL always be for all matches, not just the ones shown.

#### Scenario: Result count
- **WHEN** 7 products match the current filters
- **THEN** the interface shows "7 products" (or an equivalent count) above the results

#### Scenario: Free-of indicator
- **WHEN** the exclude list is ["palm oil"]
- **THEN** each result shows "No palm oil listed" (or equivalent wording that refers to the label)

#### Scenario: Partial label warning
- **WHEN** the exclude list is ["palm oil"] and a result's label status is "partial"
- **THEN** that result shows "No palm oil listed" together with a "Some ingredients not recognised" notice

#### Scenario: Empty results guidance
- **WHEN** no products match
- **THEN** the interface shows an empty state that names the active filters and offers to clear all filters

#### Scenario: Show more
- **WHEN** 230 products match and the first page shows 50
- **THEN** the count says 230, and activating "Show more" appends the next 50 without losing the user's scroll position

### Requirement: Product detail
Selecting a result SHALL open a product detail view with name, brand, category, net quantity (when known), offers, label status, diet compatibility, the full ingredient list in label order (including sub-ingredients), any "may contain" traces, and a nutrition table. Ingredients matching an included term SHALL be highlighted. Unrecognised ingredient entries SHALL be shown in label order and visibly marked as not recognised. When the label is missing, the view SHALL say that no ingredient list is available. The detail view SHALL have its own URL, and going back SHALL return to the results with the filters unchanged.

#### Scenario: Open detail
- **WHEN** the user selects a product in the results
- **THEN** the product detail view shows its ingredients in label order and its nutrition table

#### Scenario: Included ingredients highlighted
- **WHEN** the include list is ["oats"] and the user opens a product containing oats
- **THEN** the oats entry in the ingredient list is visibly highlighted

#### Scenario: Unrecognised entry marked
- **WHEN** the user opens a product with an unrecognised entry "INS 476"
- **THEN** "INS 476" is shown in its label position, marked as not recognised

#### Scenario: Traces shown
- **WHEN** the user opens a product that may contain peanuts
- **THEN** the view shows "May contain: peanuts" separately from the ingredient list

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
Every view SHALL show a footer stating that product data is crowdsourced from Open Food Facts, may be incomplete or out of date, and should be checked against the pack, and crediting Open Food Facts with a link and its licence (ODbL).

#### Scenario: Footer credit
- **WHEN** the user views the results, a product detail or the preferences screen
- **THEN** the footer shows the crowdsourced-data disclaimer and a link crediting Open Food Facts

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

### Requirement: Preferences screen
The interface SHALL provide a preferences screen with its own URL, reachable from every view, where the user sets their diet, ingredients and groups to avoid, limit and prefer (using the same suggestions as the filter builder), and nutrition goals. Saving SHALL create an anonymous profile on first use, without asking for personal details, and SHALL remember it in this browser. The screen SHALL explain that preferences are stored anonymously, and SHALL let the user delete them. After deletion the browser SHALL forget the profile.

#### Scenario: First save creates profile
- **WHEN** a user with no profile sets the diet "vegetarian" and saves
- **THEN** a profile is created and stored for this browser, and reopening the screen shows "vegetarian"

#### Scenario: Same term in two lists prevented
- **WHEN** "sugar" is in Prefer and the user adds "sugar" to Avoid
- **THEN** "sugar" moves to Avoid and is removed from Prefer

#### Scenario: Delete preferences
- **WHEN** the user deletes their preferences
- **THEN** the profile is deleted on the server, the browser forgets it, and the screen shows empty preferences

#### Scenario: Lost profile
- **WHEN** the browser's stored profile is rejected by the server (for example because it was deleted elsewhere)
- **THEN** the browser forgets it and the screen shows empty preferences without an error page

### Requirement: Recommendation order and reasons in results
When the user has preferences, the results SHALL offer a "Recommended for you" order next to the default order. In that order, each result SHALL show its top reasons, and the list SHALL say how many matching products were left out by the user's preferences, with a link to the preferences screen. Without preferences, the results SHALL invite the user to set them.

#### Scenario: Switch to recommended
- **WHEN** a user with preferences picks "Recommended for you"
- **THEN** results are reordered, each shows its reasons, and the left-out count is shown

#### Scenario: Invitation without preferences
- **WHEN** a user without preferences views the results
- **THEN** a prompt to set preferences is shown instead of the recommended order

### Requirement: Better choices on product detail
When the user has preferences, the product detail view SHALL show up to five "Better choices" with each one's comparison reasons, linking to their detail views. The view SHALL also state whether the viewed product fits the user's preferences and, if not, which hard rule it breaks (for example "Contains palm oil, which you avoid" or "Not known to be vegetarian").

#### Scenario: Product breaks a rule
- **WHEN** a user who avoids palm oil opens a product containing palm oil
- **THEN** the view says it contains palm oil, which the user avoids, and lists better choices when any exist

#### Scenario: Alternatives link through
- **WHEN** the user selects a better choice
- **THEN** that product's detail view opens, and going back returns to the previous product

### Requirement: Navigation between pages
The interface SHALL provide navigation to Browse, Ask and Your preferences on every page, and SHALL show which page is current. Until AI search is available, Ask SHALL show a page saying it is coming soon, with a link back to Browse.

#### Scenario: Navigate to Browse
- **WHEN** the user is on Your preferences and chooses Browse
- **THEN** the browse page opens with the filters from the URL, if any

### Requirement: Shelf grid on the browse page
The browse page SHALL show the shelves with their product counts: always in the filter column on wide screens, with the chosen shelf marked, and on narrow screens only until a filter is set. Choosing a shelf SHALL limit the results to it and show the shelf as a removable chip with the other filters; choosing the marked shelf again SHALL clear it. Removing the chip SHALL return to the whole catalog and keep the other filters.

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
