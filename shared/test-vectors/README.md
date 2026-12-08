# Shared test vectors

Input → expected cases for the ingredient rules, read by **both** the TypeScript tests (Vitest,
`src/domain/vectors.test.ts`) and the Python tests (pytest, `backend/tests/test_vectors.py`).
A rule change made in only one language fails the other language's tests.

| File | What it checks |
|---|---|
| `fixture-catalog.json` | Small vocabulary + products used by the other files |
| `normalize.json` | `normalize` and `normalizeLabelText` |
| `resolution.json` | name / synonym → canonical ingredient id (`null` = unresolved) |
| `composition.json` | product id → full composition (ingredients, sub-ingredients, groups) |
| `filters.json` | include/exclude lists → matching product ids, in catalog order |
| `validation.json` | broken products / vocabularies → the product ids and message fragments reported |
| `label-filters.json` | products with a label status, composition and text hits → include/exclude/complete-only results (the API's SQL filter follows the same rule) |
| `diets.json` | label entries (resolved with `src/data/vocabulary.json`), label status and OFF analysis tags → diet flags. Python only: diets are derived at load time |
