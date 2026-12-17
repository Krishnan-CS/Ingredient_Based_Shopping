# catalog-api Specification

## Purpose

An HTTP API that serves the product catalog, the ingredient vocabulary and include/exclude search, so clients can browse a catalog too large to ship to the browser.

## Requirements

### Requirement: Filtered product search
The API SHALL return products that match an include list and an exclude list of ingredient or group terms. The matching rules SHALL be the same as the ingredient-search capability: a product matches when it contains every included term and none of the excluded terms, counting sub-ingredients, synonyms and group membership. Terms SHALL be given by their canonical ids. Unknown term ids SHALL be ignored and listed in the response, not treated as an error. Products in the "Non-food" category SHALL NOT be returned by a search, with or without filters; they remain available by id.

#### Scenario: Exclude via API
- **WHEN** a client requests products excluding `palm-oil`
- **THEN** the response contains no product whose composition includes palm oil or any of its synonyms

#### Scenario: Include and exclude via API
- **WHEN** a client requests products including `millets` and excluding `added-sugars`
- **THEN** every returned product contains millets and no member of the "Added sugars" group

#### Scenario: Same results as the browser engine
- **WHEN** the same include and exclude lists are applied by the API and by the in-browser engine to the same catalog
- **THEN** both return the same set of product ids

#### Scenario: Non-food left out
- **WHEN** a client requests products with no filters and the catalog holds a shampoo in the "Non-food" category
- **THEN** the shampoo is not in the response

#### Scenario: Unknown term ignored
- **WHEN** a client requests products excluding `palm-oil` and `xyz`
- **THEN** the response applies only `palm-oil`, succeeds, and reports `xyz` as ignored

### Requirement: Paged results with a total count
Search results SHALL be returned in pages, in a stable order. Each response SHALL include the total number of matching products, the page size, and a way to request the next page. The page size SHALL have a default and a maximum, and a larger requested size SHALL be reduced to the maximum.

#### Scenario: Total count
- **WHEN** 7 products match and the client requests a page of 5
- **THEN** the response contains 5 products, a total of 7, and a reference to the next page

#### Scenario: Last page
- **WHEN** the client requests the page after the last product
- **THEN** the response contains no products, the same total, and no next-page reference

#### Scenario: Oversized page request
- **WHEN** a client requests more products per page than the maximum
- **THEN** the response contains at most the maximum number of products

### Requirement: Product detail
The API SHALL return one product by id with all of its catalog fields: name, brand, category, net quantity, ingredient entries in label order with sub-ingredients and their canonical ids, nutrition facts with unknown values kept distinct from zero, offers, barcode and provenance.

#### Scenario: Existing product
- **WHEN** a client requests a product id that exists
- **THEN** the response contains the full product record

#### Scenario: Unknown product
- **WHEN** a client requests a product id that does not exist
- **THEN** the API responds with a "not found" status and an error body naming the id

### Requirement: Vocabulary and term counts
The API SHALL return the ingredient vocabulary (ingredients and groups with display names, synonyms, group members and group rationale) and, for each term, how many catalog products contain it. Clients use this for suggestions and to rank them.

#### Scenario: Vocabulary contents
- **WHEN** a client requests the vocabulary
- **THEN** the response includes "Refined wheat flour" with the synonym "maida" and the group "Added sugars" with its members

#### Scenario: Term counts
- **WHEN** 3 catalog products contain palm oil
- **THEN** the term count for `palm-oil` is 3

### Requirement: Consistent error responses
Every error response SHALL use one machine-readable format with a status code, an error code and a human-readable message. Invalid parameters SHALL return a client-error status and name the invalid parameter. Unexpected failures SHALL return a server-error status without exposing internal details such as stack traces or SQL.

#### Scenario: Invalid parameter
- **WHEN** a client requests a page size of "abc"
- **THEN** the API responds with a client-error status and a message naming the page size parameter

#### Scenario: Internal failure hidden
- **WHEN** the database query fails unexpectedly
- **THEN** the API responds with a server-error status and a generic message, and the details are written to the server log only

### Requirement: Health check
The API SHALL expose a health endpoint that reports whether the service is running and whether it can reach the database.

#### Scenario: Database down
- **WHEN** the database is unreachable
- **THEN** the health endpoint reports the service as unhealthy and names the database as the failing dependency

### Requirement: Read-only catalog over HTTP
Catalog data (products, vocabulary, offers) SHALL NOT be modifiable through the public API. It SHALL change only through the data loading process.

#### Scenario: No write endpoints
- **WHEN** a client sends a request to create, change or delete a product through the API
- **THEN** the API responds with a "method not allowed" or "not found" status and the catalog is unchanged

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
