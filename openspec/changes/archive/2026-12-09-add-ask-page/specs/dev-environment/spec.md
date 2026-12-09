## ADDED Requirements

### Requirement: Optional local AI service
The compose stack SHALL offer an optional local language-model service, started only when asked for, that uses the GPU when one is available. The model service URL, the model name and whether AI search is enabled SHALL be set through environment variables with documented defaults. The stack without the AI service SHALL start and work as before, with AI search reported as unavailable.

#### Scenario: Start without AI
- **WHEN** a developer runs the usual start command without the AI option
- **THEN** every service except the model starts, and the Ask page reports AI search as unavailable

#### Scenario: Start with AI
- **WHEN** a developer starts the stack with the AI option and has pulled the configured model
- **THEN** the Ask page interprets requests
