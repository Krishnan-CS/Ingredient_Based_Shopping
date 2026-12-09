## ADDED Requirements

### Requirement: One-off preferences for a single request
The recommendation engine SHALL accept preferences supplied with a single request (for example from an Ask interpretation) instead of, or in addition to, a saved profile. With both, the saved diet and Avoid terms SHALL apply as hard rules. The request's Avoid terms SHALL be added to them. The request's diet SHALL apply only when no saved diet is set. The request's Prefer, Limit and nutrition goals SHALL be used for scoring. One-off preferences SHALL never be stored. Eligibility, scoring, reasons and ordering SHALL otherwise follow the same rules as for a saved profile.

#### Scenario: One-off only
- **WHEN** a request without a saved profile prefers millets and limits added sugars
- **THEN** results are ranked by those preferences, with reasons, and nothing is saved

#### Scenario: Saved hard rules kept
- **WHEN** the saved profile is vegetarian and avoids peanuts, and the request prefers oats
- **THEN** every result is vegetarian "yes" and contains no peanuts, and oats raise the score
