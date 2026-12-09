# ask Specification

## Purpose

Lets people describe what they want in plain language and get the matching filters and products, with a local language model interpreting the request and the existing catalog filters and recommendation engine finding and ranking the products.

## Requirements

### Requirement: Request interpreted into filters
The Ask feature SHALL turn a plain-language request of 1 to 500 characters into a structured interpretation with these parts:
- a shelf;
- ingredients or groups to include, avoid, prefer and limit;
- nutrient thresholds;
- a diet;
- whether "Fewer additives" applies;
- a list of the parts of the request it could not express.

Every part of the interpretation SHALL be expressible with the browse page's filters or the preference fields. Ingredient names SHALL be resolved through the vocabulary's names and synonyms. A name that resolves to no term SHALL be listed as not understood, not replaced by a guess. A request outside the length limits SHALL be rejected with a validation error.

#### Scenario: Example request
- **WHEN** the user asks for "muesli with low added sugars, high protein and clean ingredients"
- **THEN** the interpretation has the "Muesli and granola" shelf, an added-sugars limit or maximum, a protein minimum or high-protein preference, and "Fewer additives"

#### Scenario: Unknown ingredient
- **WHEN** the request says "without xanthophyllum"
- **THEN** "xanthophyllum" is listed as not understood and no other term is excluded in its place

#### Scenario: Hinglish
- **WHEN** the request is "maida free biscuits"
- **THEN** the interpretation has the "Cookies and biscuits" shelf and refined wheat flour to avoid

#### Scenario: Too long
- **WHEN** the request is 501 characters
- **THEN** the response is a validation error and no model is called

### Requirement: Products come only from the catalog
The Ask feature SHALL NOT present any product, claim or reason produced by the model. Results SHALL be found by the catalog filters and ordered by the recommendation engine using the interpretation, with the engine's reasons, exactly as the same filters and preferences would give on the browse page.

#### Scenario: Same results as Browse
- **WHEN** the user opens a request's interpretation in Browse with the recommended order
- **THEN** Browse lists the same products in the same order

### Requirement: Interpretation shown and editable
The Ask page SHALL show the interpretation as removable chips grouped by kind (shelf, include, avoid, prefer, limit, nutrients, diet, "Fewer additives"), and SHALL list the parts it did not understand. Removing a chip SHALL update the results without asking the model again. An "Open in Browse" action SHALL open the browse page with the current filters in its URL.

#### Scenario: Remove a misunderstood chip
- **WHEN** the interpretation wrongly includes "Oats" and the user removes that chip
- **THEN** the results update without oats as a requirement, and no new model request is made

#### Scenario: Open in Browse
- **WHEN** the user chooses "Open in Browse"
- **THEN** the browse page opens with the shelf, exclusions and nutrient thresholds from the interpretation

### Requirement: Saved preferences still apply
When the user has saved preferences, their diet and avoided ingredients SHALL apply as hard rules to Ask results in addition to the interpretation, and the page SHALL say so. The interpretation SHALL NOT change the saved preferences.

#### Scenario: Saved avoid list
- **WHEN** the saved preferences avoid peanuts and the request doesn't mention peanuts
- **THEN** no product containing peanuts is in the results, and the page notes that saved preferences were applied

### Requirement: Model unavailable
When AI search is turned off, or the model does not answer within 20 seconds, or its answer doesn't fit the schema after one retry, the request SHALL fail with a clear "AI search unavailable" error. The Ask page SHALL then say that AI search is off and link to Browse. Every other page SHALL keep working.

#### Scenario: Model not running
- **WHEN** the model service is stopped and the user submits a request
- **THEN** the page says AI search is unavailable and offers a link to Browse

### Requirement: Request privacy
The text of a request SHALL NOT be stored, logged, or sent anywhere except the configured model service. The interpretation SHALL NOT be saved to the user's profile.

#### Scenario: Not logged
- **WHEN** a request is processed with logging at its most detailed level
- **THEN** the logs contain no part of the request text

### Requirement: Interpretation quality is measured
The project SHALL keep an evaluation set of at least 40 example requests, each with its expected interpretation, including Indian product names, Hinglish and vague wording. A command SHALL score a model's interpretations against it field by field. The default model SHALL be the best-scoring one among those evaluated, and its score SHALL be recorded in the documentation.

#### Scenario: Run the evaluation
- **WHEN** a developer runs the evaluation command against a running model
- **THEN** it prints the accuracy for each field and overall
