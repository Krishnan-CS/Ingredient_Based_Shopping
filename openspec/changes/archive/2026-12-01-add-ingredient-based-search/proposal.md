## Why

Shoppers who avoid certain ingredients (palm oil, added sugar, maida, allergens) or look for specific ones (millets, whole wheat) have to read every label one product at a time; grocery apps only let you search by product name or category. A prototype that finds products by ingredients, built on a small catalog of real product labels, lets us check the filtering experience and the data model before we connect real retailers such as Instamart and Amazon.

## What Changes

- New mobile-first web app (greenfield; the repository has no application code yet).
- A small sample catalog (~25–40 packaged food products common in India) built from real label data in [Open Food Facts](https://world.openfoodfacts.org) (OFF), each with barcode (GTIN), brand, category, pack size, ordered ingredient list, and per-100 g/ml nutrition facts.
- An offline import script that fetches candidate products from the OFF API, maps them to our schema, and writes the bundled JSON for review and curation. It runs at authoring time, not in the browser.
- No prices in this change: OFF has none, so products have no offers and show "Price unavailable". Prices arrive with the retailer-integration change, joined to products by barcode.
- Ingredient search with two lists the user builds:
  - **Include**: products must contain *all* of these ingredients.
  - **Exclude**: products must contain *none* of these ingredients.
- Ingredient matching that tolerates common synonyms and variants (e.g. "maida" ≈ "refined wheat flour", "palm oil" also matches "palmolein").
- Ingredient autocomplete drawn from the catalog's known ingredients.
- Product results list and product detail view showing ingredients (with matched/excluded ones highlighted) and a nutrition table.
- A catalog data model and data-source interface that are not tied to any retailer, so retailer listings (Instamart, Amazon, etc.) can be added later without changing the filter logic.
- Filter state saved in the URL, so a search can be bookmarked or shared.

**Non-goals (this change):** nutrient-based filtering (we model and display the data now, and filter on it in a later change), live retailer integrations, user accounts, a backend or database, recommendations or scoring.

## Capabilities

### New Capabilities
- `product-catalog`: Product data model (identity, ingredients, nutrition facts, retailer-agnostic offers), the bundled sample dataset, ingredient name normalization and synonyms, and the data-source abstraction for future retailer adapters.
- `ingredient-search`: Include/exclude ingredient filtering, matching semantics, ingredient autocomplete, and saving filter state in the URL.
- `product-browsing`: Mobile-first UI for building filters, viewing results, and viewing product details (ingredients and nutrition).

### Modified Capabilities
<!-- None: there are no existing specs. -->

## Impact

- New front-end codebase (static single-page app; see design.md for the stack).
- New dependencies: front-end build tooling and test runner only. No backend. The app calls no external APIs at runtime; only the offline import script calls the OFF API.
- The sample data is crowdsourced (OFF) and then curated; labels may not match current packs. OFF data is under the Open Database License (ODbL), so the app and the data folder credit Open Food Facts, and the derived catalog stays under ODbL.
- Sets the base schema that later nutrient-filter and retailer-integration changes will build on.
