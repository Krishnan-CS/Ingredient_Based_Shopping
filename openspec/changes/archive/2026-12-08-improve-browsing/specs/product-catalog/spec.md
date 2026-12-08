## ADDED Requirements

### Requirement: Additives in the vocabulary
The vocabulary SHALL contain food additives as canonical ingredients. Each additive SHALL be resolvable by its E number, its INS number (with or without the "INS" prefix, and with sub-letters such as "500(ii)"), its common names, and its source taxonomy identifier. Additives SHALL belong to class groups (named so they don't clash with the class names on labels, for example "Emulsifier additives"): at least emulsifiers, raising agents, acidity regulators, antioxidants, preservatives, thickeners and stabilisers, flavour enhancers, artificial sweeteners, artificial colours, natural colours and glazing agents. A label that names only a class ("emulsifier") SHALL resolve to the class's general term, not to a specific additive.

#### Scenario: E number, INS number and name agree
- **WHEN** the names "E322", "INS 322" and "lecithin" are resolved
- **THEN** all three resolve to the same additive, which is in the emulsifier additives group

#### Scenario: Source-specific name keeps its source
- **WHEN** the name "soy lecithin" is resolved
- **THEN** it resolves to soy lecithin, which is in both the emulsifier additives group and the soy group

#### Scenario: Sub-numbered additive
- **WHEN** the names "E500ii", "INS 500(ii)" and "sodium bicarbonate" are resolved
- **THEN** all three resolve to the same additive, which is in the raising agent additives group

#### Scenario: Class name only
- **WHEN** a label lists "emulsifier" without a number
- **THEN** the entry resolves to the general emulsifier term and the product contains the emulsifier additives group

### Requirement: Additives of possibly animal origin
Each additive SHALL record, for each diet it could rule out, whether it rules that diet out always or only sometimes, based on its source origin. An additive that always rules a diet out SHALL make a product "no" for that diet. An additive that only sometimes rules a diet out (for example E471 mono- and diglycerides, which may come from animal fat) SHALL make a product "unknown" for that diet, never "yes", unless the label states a plant source for that entry or, for vegetarian and eggetarian only, the pack carries a vegetarian mark (see "Diet marks on the pack").

#### Scenario: Carmine is not vegetarian
- **WHEN** a product with a complete label contains E120 (carmine)
- **THEN** it is marked "no" for vegetarian, eggetarian, vegan and Jain

#### Scenario: Uncertain origin is unknown
- **WHEN** a product with a complete label contains E471 and nothing else that rules out vegan
- **THEN** it is marked "unknown" for vegan

#### Scenario: Stated plant source
- **WHEN** a product with a complete label contains "E471 (from vegetable oil)" and nothing else that rules out vegan
- **THEN** that entry does not stop the product from being "yes" for vegan

#### Scenario: Vegetarian mark resolves uncertain additives
- **WHEN** a product with a complete label contains E471, nothing in it rules out vegetarian, and its pack carries the FSSAI green dot
- **THEN** it is marked "yes" for vegetarian and eggetarian, and "unknown" for vegan

### Requirement: Diet marks on the pack
A product SHALL record the diet marks its source reports for the pack: the Indian vegetarian mark (green dot), the non-vegetarian mark (brown dot), and vegetarian or vegan labels. A vegetarian mark SHALL count as the manufacturer's declaration that ingredients of uncertain origin are not animal-derived, for vegetarian and eggetarian only. It SHALL NOT override an ingredient that always rules a diet out, and SHALL NOT make a product with an incomplete label "yes". A non-vegetarian mark SHALL make the product "no" for vegetarian, eggetarian, vegan and Jain, whatever its ingredients. The product detail SHALL show a recorded mark (for example "Vegetarian mark on pack").

#### Scenario: Brown dot
- **WHEN** a product's pack carries the non-vegetarian mark and no recognised ingredient is animal-derived
- **THEN** it is marked "no" for vegetarian

#### Scenario: Mark does not override a definite ingredient
- **WHEN** a product carries the green dot but its label lists gelatin
- **THEN** it is marked "no" for vegetarian

#### Scenario: Mark does not complete a label
- **WHEN** a product carries the green dot and its label status is "partial"
- **THEN** it is not marked "yes" for vegetarian
