# preference-profiles Specification

## Purpose

Anonymous profiles that store a user's explicit food preferences (diet, things to avoid, things to prefer, nutrition goals), so recommendations can account for them without the user creating an account.

## Requirements

### Requirement: Anonymous profile creation
A client SHALL be able to create a profile without signing up or giving any personal details. Creating a profile SHALL return a profile id and a secret access token. The token SHALL be returned only once, at creation. The server SHALL store only a one-way hash of the token.

#### Scenario: Create profile
- **WHEN** a client asks to create a profile
- **THEN** the response contains a new profile id, a secret token, and an empty set of preferences

#### Scenario: Token not stored in plain form
- **WHEN** the profile storage is inspected
- **THEN** the token does not appear in it; only a hash of it does

### Requirement: Token-protected access
Reading, updating and deleting a profile SHALL require that profile's token. A request with a missing or wrong token SHALL be rejected, and the response SHALL NOT reveal whether the profile id exists.

#### Scenario: Correct token
- **WHEN** a client reads its profile with the token it received at creation
- **THEN** the response contains the profile's preferences

#### Scenario: Wrong token
- **WHEN** a client reads a profile with a token belonging to a different profile
- **THEN** the request is rejected with an "unauthorized" status

#### Scenario: Unknown profile id
- **WHEN** a client sends a token for a profile id that does not exist
- **THEN** the request is rejected with the same "unauthorized" status as a wrong token

### Requirement: Explicit preference fields
A profile SHALL hold these explicit preferences, each optional:
- **Diet**: one of none, vegetarian, eggetarian, vegan, or Jain.
- **Avoid**: ingredient or group terms the user wants to avoid strictly, such as allergens.
- **Limit**: ingredient or group terms the user would rather have less of, without excluding them.
- **Prefer**: ingredient or group terms the user would like more of.
- **Nutrition goals**: zero or more of low sugar, low sodium, low saturated fat, high protein, and high fibre.

Every term SHALL be a canonical term id from the vocabulary. The same term SHALL NOT appear in more than one of Avoid, Limit and Prefer.

#### Scenario: Save preferences
- **WHEN** a client saves diet "vegetarian", avoid ["peanut"], prefer ["millets"] and the goal "low sugar"
- **THEN** reading the profile returns exactly those preferences

#### Scenario: Unknown term rejected
- **WHEN** a client saves avoid ["unobtainium"]
- **THEN** the update is rejected with a client-error status naming the unknown term, and the stored preferences are unchanged

#### Scenario: Term in two lists rejected
- **WHEN** a client saves "sugar" in both Avoid and Prefer
- **THEN** the update is rejected with a client-error status naming the conflicting term

#### Scenario: Unknown diet rejected
- **WHEN** a client saves the diet "carnivore"
- **THEN** the update is rejected with a client-error status listing the allowed diets

### Requirement: Whole-profile update
Updating a profile SHALL replace all of its preferences at once. A failed update SHALL leave the previous preferences unchanged. Each successful update SHALL record when the profile was last changed.

#### Scenario: Replace preferences
- **WHEN** a profile has prefer ["oats"] and the client saves prefer ["millets"]
- **THEN** the profile's prefer list is ["millets"]

### Requirement: Profile deletion
A client SHALL be able to delete its profile with its token. Deletion SHALL permanently remove the profile and its preferences. Afterwards the token SHALL no longer give access.

#### Scenario: Delete profile
- **WHEN** a client deletes its profile and then tries to read it with the same token
- **THEN** the read is rejected with an "unauthorized" status, and no preferences for that profile remain in storage

### Requirement: Preferences use only explicit input
The system SHALL store only the preferences the user entered. It SHALL NOT record browsing, searches, product views or other behaviour against a profile.

#### Scenario: Browsing not recorded
- **WHEN** a client with a profile searches and opens product details
- **THEN** the profile's stored data is unchanged

### Requirement: Ready for accounts later
A profile SHALL be identified independently of any future user account, so a later change can link an existing anonymous profile to an account without losing its preferences.

#### Scenario: Profile has no account
- **WHEN** a profile is created
- **THEN** it is usable on its own, with no account attached
