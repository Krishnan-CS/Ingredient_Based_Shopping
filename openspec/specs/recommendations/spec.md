# recommendations Specification

## Purpose

Ranks products and suggests better alternatives from a user's explicit preferences (diet, ingredients to avoid, limit or prefer, and nutrition goals). Every recommendation comes with reasons the user can check against the label.

## Requirements

### Requirement: Hard rules are never broken
A product SHALL be eligible for recommendation only when all of these hold:
- Its label status is "complete".
- It is marked "yes" for the profile's diet, when a diet is set.
- Its composition contains none of the profile's Avoid terms.
- Its declared allergens and traces ("may contain") include none of the profile's Avoid terms.

Products that are not eligible SHALL NOT appear in recommendations or in alternatives, whatever their score.

#### Scenario: Avoided allergen in traces
- **WHEN** the profile avoids "peanut" and a product's ingredients have no peanut but it "may contain peanuts"
- **THEN** the product is not recommended

#### Scenario: Diet unknown is not eligible
- **WHEN** the profile's diet is vegetarian and a product is marked "unknown" for vegetarian
- **THEN** the product is not recommended

#### Scenario: Incomplete label not eligible
- **WHEN** a product's label status is "partial", even if none of its recognised ingredients is avoided
- **THEN** the product is not recommended

### Requirement: Preference scoring
Eligible products SHALL be ranked by a score built from the profile's soft preferences only:
- Each Prefer term in the composition SHALL raise the score.
- Each Limit term in the composition SHALL lower it.
- Each nutrition goal SHALL raise the score when the product meets the goal's "good" threshold, and SHALL lower it when the goal has a "poor" threshold and the product is past it. Thresholds are set per 100 g or per 100 ml, with separate values for drinks.
- A goal SHALL neither raise nor lower the score when the nutrient it needs is unknown.

Ties SHALL be broken by a lower NOVA processing group first (unknown NOVA sorts last), then by higher popularity, then by name, then by id. The same profile and the same catalog SHALL always give the same order.

#### Scenario: Preferred ingredient ranks higher
- **WHEN** the profile prefers "millets" and two otherwise equal eligible products differ only in that one contains millets
- **THEN** the product containing millets ranks higher

#### Scenario: Low sugar goal
- **WHEN** the profile has the goal "low sugar" and product A has 3 g sugars per 100 g while product B has 30 g, and they are otherwise equal
- **THEN** product A ranks above product B

#### Scenario: Unknown nutrient is neutral
- **WHEN** the profile has the goal "high fibre" and a product's fibre is unknown
- **THEN** that goal neither raises nor lowers the product's score, and no fibre reason is shown for it

#### Scenario: Deterministic order
- **WHEN** the same recommendation request is made twice with no change to the profile or catalog
- **THEN** both responses list the same products in the same order

### Requirement: Reasons for every recommendation
Each recommended product SHALL come with the reasons that affected its rank: which diet it fits, which preferred and limited ingredients it contains, and which nutrition goals it meets or misses, with the actual value per 100 g or 100 ml. Every reason SHALL be checkable against the product's label data. A reason SHALL NOT claim more than the label says.

#### Scenario: Reason with value
- **WHEN** a product ranks higher because it meets the "low sugar" goal with 3 g sugars per 100 g
- **THEN** its reasons include "Low sugar: 3 g per 100 g" (or equivalent wording with the value)

#### Scenario: Avoided ingredient wording
- **WHEN** the profile avoids palm oil and a product is recommended
- **THEN** the reason says palm oil is not listed on the label, not that the product is free of palm oil

### Requirement: Recommended order within a search
When a profile has at least one preference set, the user SHALL be able to order the results of the current include/exclude search by recommendation. This order SHALL show only eligible products, and SHALL say how many matching products were left out by the hard rules.

#### Scenario: Recommended order respects search filters
- **WHEN** the search includes "oats" and the user picks the recommended order
- **THEN** every listed product contains oats, is eligible for the profile, and is ordered by score

#### Scenario: Hidden count
- **WHEN** 40 products match the search and 15 of them break the profile's hard rules
- **THEN** the recommended order lists 25 products and says 15 were left out because of the user's preferences

### Requirement: Better alternatives
For a product being viewed, the system SHALL offer up to five alternatives. Each SHALL be eligible for the profile, in the same category, and different from the viewed product. If the viewed product is itself eligible, each alternative SHALL have a strictly higher score than it. Alternatives SHALL be ordered by score. Each SHALL have reasons that compare it with the viewed product, using values from both labels.

#### Scenario: Higher-scoring alternatives only
- **WHEN** the user views an eligible biscuit with score 2 and the profile has goals
- **THEN** every alternative shown is an eligible biscuit with a score above 2

#### Scenario: Comparison reason
- **WHEN** an alternative has 4 g sugars per 100 g and the viewed product has 18 g, and the profile has the goal "low sugar"
- **THEN** that alternative's reasons include "Less sugar: 4 g vs 18 g per 100 g" (or equivalent wording with both values)

#### Scenario: No alternatives
- **WHEN** no eligible product in the same category scores higher than the viewed product
- **THEN** no alternatives are shown, and no error is raised

### Requirement: No preferences, no recommendations
Without a profile, or with a profile that has no preferences set, the system SHALL NOT produce recommendations or alternatives. It SHALL instead tell the user that setting preferences enables them. Search and browsing SHALL work as before.

#### Scenario: No profile
- **WHEN** a user without a profile opens the results
- **THEN** the recommended order is not offered, and the user is invited to set preferences

### Requirement: Explicit input only
Recommendations SHALL depend only on preferences the user has stated and the catalog: the profile's stored preferences, and any one-off preferences supplied with the same request. They SHALL NOT use browsing history, earlier searches or requests, other users' data or any other behaviour.

#### Scenario: Browsing doesn't change recommendations
- **WHEN** a user opens ten product details and then requests recommendations again
- **THEN** the recommendations are the same as before

#### Scenario: One-off preferences don't carry over
- **WHEN** a request supplies one-off preferences, and the user then requests recommendations without them
- **THEN** the recommendations are the same as before that request

### Requirement: One-off preferences for a single request
The recommendation engine SHALL accept preferences supplied with a single request (for example from an Ask interpretation) instead of, or in addition to, a saved profile. With both, the saved diet and Avoid terms SHALL apply as hard rules. The request's Avoid terms SHALL be added to them. The request's diet SHALL apply only when no saved diet is set. The request's Prefer, Limit and nutrition goals SHALL be used for scoring. One-off preferences SHALL never be stored. Eligibility, scoring, reasons and ordering SHALL otherwise follow the same rules as for a saved profile.

#### Scenario: One-off only
- **WHEN** a request without a saved profile prefers millets and limits added sugars
- **THEN** results are ranked by those preferences, with reasons, and nothing is saved

#### Scenario: Saved hard rules kept
- **WHEN** the saved profile is vegetarian and avoids peanuts, and the request prefers oats
- **THEN** every result is vegetarian "yes" and contains no peanuts, and oats raise the score
