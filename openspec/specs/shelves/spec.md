# shelves Specification

## Purpose

Lets people browse the catalog by the shelves they actually shop from (muesli, protein bars, cookies, namkeen and so on) and search within one shelf.

## Requirements

### Requirement: Curated shelf list
The catalog SHALL define a curated list of shelves. Each shelf SHALL have a stable id, a display name, and assignment rules based on a product's source category tags and, where needed, its name. The list SHALL include at least: breakfast cereals, muesli and granola, oats, protein bars, cookies and biscuits, namkeen, chips and crisps, instant noodles, chocolates, spreads, juices and drinks, dairy drinks, flours and atta, and pulses. Changing the list SHALL need only the curation file and a catalog reload.

#### Scenario: Shelf has an id and a name
- **WHEN** the shelf list is read
- **THEN** each shelf has a unique id (for example `protein-bars`) and a display name (for example "Protein bars")

### Requirement: Products assigned to shelves
Every load SHALL assign each product to every shelf whose rules it matches, possibly none or several. Assignment SHALL depend only on the product's source data and the shelf rules, so reloading the same snapshot gives the same assignments.

#### Scenario: Assigned by category tag
- **WHEN** a product's source categories include the protein-bar category
- **THEN** the product is on the "Protein bars" shelf

#### Scenario: Assigned by name
- **WHEN** a product has no muesli category tag but its name contains "muesli"
- **THEN** the product is on the "Muesli and granola" shelf

#### Scenario: Several shelves
- **WHEN** a product's categories include both oats and breakfast cereals
- **THEN** the product is on both the "Oats" and the "Breakfast cereals" shelves

#### Scenario: No shelf
- **WHEN** a product matches no shelf rule
- **THEN** the product is on no shelf and can still be found by search

### Requirement: Shelf counts
For each shelf, the application SHALL report how many products are on it and how many of those have a complete label.

#### Scenario: Counts
- **WHEN** 99 products are on the "Protein bars" shelf and 40 of them have complete labels
- **THEN** the shelf is reported with 99 products and 40 complete

### Requirement: Search within a shelf
A search MAY be limited to one shelf. Within a shelf, every other filter (include, exclude, quick exclusions, nutrient thresholds, "Only fully recognised labels") and the recommended order SHALL work exactly as they do on the whole catalog. An unknown shelf id SHALL be ignored and reported, not treated as an error.

#### Scenario: Shelf and exclusion
- **WHEN** the user searches the "Cookies" shelf excluding palm oil
- **THEN** every result is on the "Cookies" shelf and none contains palm oil

#### Scenario: Unknown shelf
- **WHEN** a search names the shelf `xyz`
- **THEN** the search runs on the whole catalog and reports `xyz` as ignored
