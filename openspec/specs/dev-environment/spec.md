# dev-environment Specification

## Purpose

Defines how a developer gets a working, reproducible copy of the whole stack (Python toolchain, database, API and web app) and runs its checks, with the same toolchain locally and in containers.

## Requirements

### Requirement: One Python environment definition
The repository SHALL contain one environment definition that pins the Python version and every backend dependency. Creating the local development environment and building the backend container SHALL both use that definition, so the two cannot drift apart.

#### Scenario: Local environment
- **WHEN** a developer creates the environment from the definition on a clean machine with conda installed
- **THEN** the backend tests can be run in it with no further installation

#### Scenario: Container matches local
- **WHEN** a dependency version is changed in the environment definition
- **THEN** the next container build uses the new version without any other file being edited

### Requirement: One-command stack
A developer SHALL be able to start the database, the API and the web app with one documented command. On first start, the stack SHALL create the database schema and load the sample catalog without manual steps. The web app SHALL reach the API without browser cross-origin errors.

#### Scenario: Fresh start
- **WHEN** a developer runs the start command on a machine with only Docker installed
- **THEN** the web app opens in a browser and shows the sample catalog's products

#### Scenario: Restart keeps data
- **WHEN** the stack is stopped and started again
- **THEN** existing preference profiles are still there and the sample catalog is not duplicated

### Requirement: Database schema migrations
Every change to the database schema SHALL be made through a versioned migration kept in the repository. Applying migrations SHALL bring an empty database or an older one to the latest schema. Applying them twice SHALL change nothing.

#### Scenario: Upgrade from empty
- **WHEN** migrations are applied to an empty database
- **THEN** the database has the latest schema

#### Scenario: Idempotent upgrade
- **WHEN** migrations are applied to a database that is already up to date
- **THEN** the command succeeds and the schema is unchanged

### Requirement: Repeatable catalog loading
The command that loads catalog data SHALL validate it with the catalog rules first, and SHALL load nothing if validation fails. Re-running it with the same data SHALL leave the database in the same state, without duplicate products. It SHALL NOT touch preference profiles.

#### Scenario: Re-run seed
- **WHEN** the sample catalog is loaded twice
- **THEN** the database contains each sample product exactly once

#### Scenario: Invalid data refused
- **WHEN** the catalog data contains two products with the same id
- **THEN** the load command exits with an error naming the duplicated id, and the database's catalog is unchanged

### Requirement: Configuration through environment variables
Database credentials, connection strings and other settings SHALL come from environment variables. The repository SHALL include an example settings file with safe local defaults and SHALL NOT contain real secrets.

#### Scenario: Example settings
- **WHEN** a developer copies the example settings file and starts the stack
- **THEN** the stack starts with local defaults

### Requirement: Checks for both languages
One documented command per language SHALL run its tests, linting and type checks: the existing commands for the web app, and equivalent ones for the backend. Backend tests that need a database SHALL run against a real PostgreSQL database, not a substitute.

#### Scenario: Backend checks
- **WHEN** a developer runs the backend check command with the stack's database running
- **THEN** the backend's unit and database tests, linter and type checker all run and report their results

### Requirement: Optional local AI service
The compose stack SHALL offer an optional local language-model service, started only when asked for, that uses the GPU when one is available. The model service URL, the model name and whether AI search is enabled SHALL be set through environment variables with documented defaults. The stack without the AI service SHALL start and work as before, with AI search reported as unavailable.

#### Scenario: Start without AI
- **WHEN** a developer runs the usual start command without the AI option
- **THEN** every service except the model starts, and the Ask page reports AI search as unavailable

#### Scenario: Start with AI
- **WHEN** a developer starts the stack with the AI option and has pulled the configured model
- **THEN** the Ask page interprets requests
