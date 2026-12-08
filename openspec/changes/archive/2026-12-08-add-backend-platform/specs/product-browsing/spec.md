## ADDED Requirements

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
