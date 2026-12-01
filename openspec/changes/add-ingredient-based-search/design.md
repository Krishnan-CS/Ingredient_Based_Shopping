## Context

The repository is empty apart from OpenSpec scaffolding, so this design picks the stack and structure. Motivation and scope are in proposal.md. Requirements are in `specs/product-catalog`, `specs/ingredient-search`, and `specs/product-browsing`.

Constraints that shape the approach:
- This is a prototype with a catalog of about 40 products, and there is no backend. All filtering can run in the browser.
- Two later changes are already known: (1) nutrient-based filters and (2) retailer integrations (Instamart, Amazon). The data model and filter engine should let both be added without rewrites.
- Indian market: prices in INR, and ingredient names mix English and common Indian terms (maida, jaggery, atta, palmolein).

## Goals / Non-Goals

**Goals:**
- A static single-page app that can be deployed to any static host.
- A pure, framework-free domain core (catalog types, validation, normalization, matching) that is fully unit-tested and reusable on a future server.
- Catalog authoring that is easy to do by hand, with validation that catches typos.

**Non-Goals:**
- Server-side rendering, SEO, offline/PWA support.
- Fuzzy or typo-tolerant search beyond normalization and synonyms.
- Internationalization. The UI is English only and the currency is INR only.

## Decisions

### 1. Stack: Vite + React + TypeScript
Static SPA built with Vite. Vitest + React Testing Library for tests. Zod for runtime validation of catalog data.
- *Why:* fast to build, typed domain model, and runtime validation is needed anyway because future retailer data arrives untyped.
- *Alternatives:* Next.js. SSR and API routes would help the retailer phase but add hosting needs the prototype does not have. We can revisit when a backend is needed, since the domain core does not depend on any framework. Plain HTML/JS: too fragile for the matching logic and data model.

### 2. Module layout
```
src/
  domain/          # no React imports
    types.ts       # Product, IngredientEntry, Nutrition, Offer, Vocabulary, Term
    normalize.ts   # name normalization
    vocabulary.ts  # build lookup maps: normalized name/synonym → canonical id
    catalog.ts     # zod schemas + validateCatalog() → { products, errors }
    match.ts       # product composition sets + filter predicate
    suggest.ts     # suggestion ranking
    urlState.ts    # parse/serialize include/exclude
  sources/
    ProductSource.ts   # interface { id; load(): Promise<RawCatalog> }
    sampleSource.ts    # imports bundled JSON
  data/
    vocabulary.json    # ingredients, synonyms, groups
    products.json      # sample catalog
  ui/                  # React components, routes, styles
```

### 3. Ingredient identity and normalization
- Canonical ingredients and groups share **one slug namespace** (e.g. `palm-oil`, `refined-wheat-flour`, `added-sugars`). Validation fails if a slug is used twice. This makes URL encoding simple and unambiguous.
- `normalize(s)`: NFKD → strip diacritics → lowercase → replace non-alphanumerics with a space → collapse whitespace → trim. Display names and every synonym go through it, and their normalized forms map to an id.
- Product ingredient entries are authored as `{ "text": "Refined Wheat Flour (Maida)", "id"?: "refined-wheat-flour", "contains"?: [ …entries ] }`. If `id` is present it is used directly. Otherwise `text` is normalized and looked up. If both fail, validation reports an error. The explicit `id` lets us handle verbose label text without adding a synonym for every phrasing.
- *Alternative:* fuzzy matching (edit distance) at search time. Rejected because false positives on an *exclude* list would mislead allergy-conscious users. Exact matching on curated synonyms is predictable.

### 4. Matching engine
- On load, each product gets a precomputed `composition: Set<slug>`: every entry's id, including nested `contains` recursively, plus the slug of every group that has one of those ids as a member.
- The filter is a list of predicates combined with AND: `includes.every(t => comp.has(t)) && !excludes.some(t => comp.has(t))`.
- Predicates are typed as `(p: IndexedProduct) => boolean`. The later nutrient change adds more predicates (e.g. `sugars_g <= 5`) without touching ingredient logic.
- At ~40 products, a linear scan on every filter change is trivially fast. No index or worker is needed.

### 5. Nutrition model
- `nutrition: { basis: "100g" | "100ml", energyKcal, proteinG, carbsG, totalSugarsG, fatG, satFatG, sodiumMg, addedSugarsG?, transFatG?, fibreG?, cholesterolMg? }`
- Unknown optional values are stored as `null`/absent, never `0`. The UI renders them as "—".
- The keys use one fixed unit each (g or mg), so future range filters can compare values directly.

### 6. Offers and sources
- `offers: { source: string; priceInr: number; mrpInr?: number; url?: string; available?: boolean; updatedAt?: string }[]`
- In the UI, a product's price is the lowest available offer price. Sample products have one `source: "sample"` offer.
- A future retailer adapter implements `ProductSource`. Merging the same physical product from several sources (by EAN/GTIN or a manual mapping) is deferred. `Product` gets an optional `gtin` field now so the data shape is ready.

### 7. Routing and URL state
- Hash-based routing (`#/` results, `#/p/:id` detail) so the app works on any static host without rewrite rules.
- Filter state lives in the query string of the hash route: `#/?in=oats,millets&ex=palm-oil,added-sugars`. The query string is the single source of truth: the UI reads filters from it and writes changes with `replace` for chip edits. As a result, the back button leaves the app or returns from a detail view instead of stepping through every chip change.
- Links to the detail view carry the current query string, so going back restores the same filters (product-browsing › Back to results).
- *Alternative:* browser history routing. It gives cleaner URLs but needs SPA fallback configuration on the host. We can switch later.

### 8. Suggestions
- Index every display name and synonym. Matching is prefix-of-any-word on the normalized form. Each suggestion is deduplicated to its canonical term and shows the matched synonym when it differs from the display name (e.g. "Refined wheat flour — maida").
- Ranking: exact match > display-name prefix > synonym prefix > word prefix. Ties are broken by how many catalog products contain the term, so common ingredients come first. Limit to 8 results.
- Groups show a "group" badge. Terms already in a list show their current state ("Excluded" or "Included").

### 9. UI approach
- Plain CSS with custom properties, written mobile-first with `min-width` media queries. No CSS framework, which keeps the bundle small.
- The results page has a sticky filter bar at the top: a search input, and under it an Include/Exclude choice. The choice is a two-button segmented control applied when a suggestion is picked, and it defaults to Exclude, because avoidance is the main use case. Chips wrap below.
- Results are cards in one column on mobile and in two or three columns from 768 px and 1200 px.
- The autocomplete uses the ARIA combobox pattern. The result count is in an `aria-live="polite"` region. Chips show a "+" or "−" prefix glyph alongside their color.
- The footer says the data is sample data and may not match current packs.

### 10. Catalog validation timing
- `validateCatalog` runs in a unit test against the bundled data, which fails CI on bad data. It also runs at app start: invalid products are dropped and logged to the console. This way a future live source with bad records degrades gracefully instead of crashing.

## Risks / Trade-offs

- [Hand-entered sample data could be inaccurate or go stale] → Source labels from brand websites or pack photos where possible, keep a `source`/`notes` field per product in the JSON, and show the sample-data disclaimer.
- [Synonym coverage gaps mean an excluded ingredient could slip through under an unexpected label name] → Validation requires every label ingredient to resolve, so gaps show up at data-entry time instead of failing silently. Retailer data will need the same "unresolved ingredient" report for review.
- [Group membership is a judgment call (e.g. is "maltodextrin" an added sugar?)] → Keep group definitions in `vocabulary.json` with a short rationale comment field, and list group members in the UI tooltip/detail so users can see what a group covers.
- [Hash routing gives less clean URLs] → Acceptable for a prototype. Routing is isolated, so switching later is low-cost.
- [Client-only architecture won't fit live retailer APIs (CORS, API keys)] → Expected. The domain core is framework-free so it can move to a backend or edge function in the integration change.

## Migration Plan

This is a greenfield deploy, so there is nothing to migrate. Build with `npm run build` and publish `dist/` to any static host (e.g. GitHub Pages, Netlify). To roll back, redeploy the previous build.

## Open Questions

- Exact product list for the sample catalog. The proposal fixes the size and categories. Which brands to use can be decided while curating the data.
- Hosting target for sharing the prototype. It doesn't affect the build because hash routing works anywhere.
