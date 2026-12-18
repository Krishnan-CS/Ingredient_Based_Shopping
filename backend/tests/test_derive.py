"""Derived product facts (label status, text hits, allergens, diets, goal states)."""

from __future__ import annotations

from typing import Any

import pytest

from app.ingest.derive import TextMatcher, derive, goal_state, label_status
from app.ingest.off_map import OffEntry
from app.ingest.resolve import resolve_entries

from .test_vectors import REAL_VOCABULARY

MATCHER = TextMatcher(REAL_VOCABULARY)
NUTRITION: dict[str, Any] = {
    "basis": "100g",
    "totalSugarsG": 3,
    "sodiumMg": 100,
    "satFatG": 1,
    "proteinG": 5,
    "energyKcal": 400,
    "fibreG": None,
}


def run(entries: list[OffEntry] | None, allergens=(), traces=(), analysis=(), nutrition=NUTRITION):
    resolved = None if entries is None else resolve_entries(entries, REAL_VOCABULARY, {})
    return derive(resolved, nutrition, allergens, traces, analysis, REAL_VOCABULARY, MATCHER)


def test_label_statuses() -> None:
    assert run([OffEntry("Sugar"), OffEntry("Salt")]).label_status == "complete"
    assert run([OffEntry("Sugar"), OffEntry("Kokum")]).label_status == "partial"
    assert run(None).label_status == "missing"
    assert label_status([]) == "missing"
    # An unrecognised sub-ingredient also makes the label partial.
    nested = [OffEntry("Spices", contains=[OffEntry("Chilli"), OffEntry("Kokum")])]
    assert run(nested).label_status == "partial"


def test_unrecognised_entries_keep_their_place_and_text() -> None:
    unknown = OffEntry("Sorghum syrup solids", "en:sorghum-syrup-solids")
    d = run([OffEntry("Sugar"), OffEntry("Spices", contains=[unknown])])
    assert d.unrecognised == [{"position": [1, 0], "text": "Sorghum syrup solids", "offId": "en:sorghum-syrup-solids"}]


def test_fractionated_palm_oil_blend_is_a_text_hit() -> None:
    d = run([OffEntry("Sugar"), OffEntry("Fractionated Palm Oil Blend")])
    assert d.label_status == "partial"
    assert "palm-oil" not in d.composition
    assert {"palm-oil", "palm-oil-group"} <= set(d.text_hits)


def test_text_hits_are_whole_words_only() -> None:
    # "oats" must not hit inside "goats milk"; "salt" must not hit inside "basalt".
    d = run([OffEntry("Goats Cheese Basalt Powder")])
    assert "oats" not in d.text_hits and "salt" not in d.text_hits


def test_traces_kept_out_of_the_composition() -> None:
    d = run([OffEntry("Sugar"), OffEntry("Cocoa Butter")], allergens=["en:milk"], traces=["en:peanuts"])
    assert "peanuts" in d.traces and "nuts-and-peanuts" in d.traces
    assert "peanuts" not in d.composition and "nuts-and-peanuts" not in d.composition
    assert "milk-and-dairy" in d.allergens


def test_unmapped_allergen_tags_are_reported() -> None:
    assert run([OffEntry("Sugar")], traces=["en:lupin"]).unmapped_allergen_tags == ["en:lupin"]


def test_off_disagreement_gives_unknown() -> None:
    d = run([OffEntry("Sugar"), OffEntry("Salt")], analysis=["en:non-vegetarian"])
    assert d.diets == {"vegetarian": "unknown", "eggetarian": "unknown", "vegan": "unknown", "jain": "unknown"}
    assert d.diet_disagreements == ["vegetarian", "eggetarian", "vegan", "jain"]


def test_diets_follow_the_composition() -> None:
    d = run([OffEntry("Rice"), OffEntry("Onion Powder"), OffEntry("Milk Solids")])
    assert d.diets == {"vegetarian": "yes", "eggetarian": "yes", "vegan": "no", "jain": "no"}


# Goal thresholds (design.md, decision 8), each row at its boundaries: (goal, nutrient values, drink, state).
GOAL_CASES = [
    ("low-sugar", {"totalSugarsG": 5}, False, 1),
    ("low-sugar", {"totalSugarsG": 5.01}, False, 0),
    ("low-sugar", {"totalSugarsG": 22.5}, False, 0),
    ("low-sugar", {"totalSugarsG": 22.51}, False, -1),
    ("low-sugar", {"totalSugarsG": 2.5}, True, 1),
    ("low-sugar", {"totalSugarsG": 2.51}, True, 0),
    ("low-sugar", {"totalSugarsG": 11.25}, True, 0),
    ("low-sugar", {"totalSugarsG": 11.26}, True, -1),
    ("low-sodium", {"sodiumMg": 120}, False, 1),
    ("low-sodium", {"sodiumMg": 121}, False, 0),
    ("low-sodium", {"sodiumMg": 600}, False, 0),
    ("low-sodium", {"sodiumMg": 601}, False, -1),
    ("low-sodium", {"sodiumMg": 120}, True, 1),
    ("low-sodium", {"sodiumMg": 300}, True, 0),
    ("low-sodium", {"sodiumMg": 301}, True, -1),
    ("low-sat-fat", {"satFatG": 1.5}, False, 1),
    ("low-sat-fat", {"satFatG": 1.51}, False, 0),
    ("low-sat-fat", {"satFatG": 5}, False, 0),
    ("low-sat-fat", {"satFatG": 5.01}, False, -1),
    ("low-sat-fat", {"satFatG": 0.75}, True, 1),
    ("low-sat-fat", {"satFatG": 0.76}, True, 0),
    ("low-sat-fat", {"satFatG": 2.5}, True, 0),
    ("low-sat-fat", {"satFatG": 2.51}, True, -1),
    # 20 g protein in 400 kcal is exactly 20 % of energy.
    ("high-protein", {"proteinG": 20, "energyKcal": 400}, False, 1),
    ("high-protein", {"proteinG": 19.9, "energyKcal": 400}, False, 0),
    ("high-protein", {"proteinG": 0, "energyKcal": 400}, False, 0),  # never "poor"
    ("high-protein", {"proteinG": 20, "energyKcal": None}, False, None),
    ("high-fibre", {"fibreG": 6, "energyKcal": 400}, False, 1),
    ("high-fibre", {"fibreG": 5.9, "energyKcal": 400}, False, 0),
    ("high-fibre", {"fibreG": 3, "energyKcal": 100}, True, 1),  # 3 g per 100 kcal
    ("high-fibre", {"fibreG": 2.9, "energyKcal": 100}, True, 0),
    ("high-fibre", {"fibreG": 0, "energyKcal": None}, False, 0),  # never "poor"
    ("high-fibre", {"fibreG": None, "energyKcal": 100}, False, None),
    ("low-sugar", {"totalSugarsG": None}, False, None),
    ("low-sodium", {}, False, None),
]


@pytest.mark.parametrize(("goal", "values", "drink", "state"), GOAL_CASES)
def test_goal_thresholds(goal: Any, values: dict[str, Any], drink: bool, state: int | None) -> None:
    assert goal_state(goal, values, drink) == state


def test_drink_basis_selects_drink_thresholds() -> None:
    d = run([OffEntry("Sugar")], nutrition={**NUTRITION, "basis": "100ml", "totalSugarsG": 4})
    assert d.goals["low-sugar"] == 0  # good for a solid (≤ 5 g), not for a drink (≤ 2.5 g)


def test_compound_with_known_parts_is_complete() -> None:
    # "Dark Chocolate Spread" is not in the vocabulary, but every part of it is.
    paste = OffEntry("Dark Chocolate Spread", contains=[OffEntry("Sugar"), OffEntry("Cocoa Solids")])
    d = run([paste, OffEntry("Salt")])
    assert d.label_status == "complete"
    assert d.unrecognised == []
    assert {"sugar", "cocoa-solids"} <= set(d.composition)
    # Its name is still searched: an excluded "chocolate" is not hidden by the parts.
    assert "chocolate" in d.text_hits


def test_compound_with_an_unknown_part_stays_partial() -> None:
    paste = OffEntry("Dark Chocolate Spread", contains=[OffEntry("Sugar"), OffEntry("Kokum")])
    d = run([paste])
    assert d.label_status == "partial"
    assert [u["position"] for u in d.unrecognised] == [[0], [0, 1]]
    # An unknown name with nothing beneath it is not made known.
    assert run([OffEntry("Kokum", contains=[])]).label_status == "partial"


def test_composite_food_without_parts_makes_the_diet_unknown() -> None:
    # Quality Street: a label that says only "chocolate" may hide milk.
    d = run([OffEntry("Chocolate"), OffEntry("Sugar")])
    assert d.label_status == "complete"
    assert d.diets["vegan"] == "unknown"
    assert d.diets["vegetarian"] == "yes"


def test_composite_food_with_listed_parts_is_decided_by_them() -> None:
    plain = OffEntry("Dark Chocolate", contains=[OffEntry("Sugar"), OffEntry("Cocoa Solids")])
    assert run([plain]).diets["vegan"] == "yes"
    milky = OffEntry("Dark Chocolate", contains=[OffEntry("Sugar"), OffEntry("Milk Solids")])
    assert run([milky]).diets["vegan"] == "no"


def test_a_known_compound_named_after_dairy_or_egg_keeps_the_diet_unknown() -> None:
    cheese = OffEntry("Cheese Seasoning", contains=[OffEntry("Salt"), OffEntry("Maltodextrin")])
    d = run([OffEntry("Potato"), cheese])
    assert d.label_status == "complete"
    assert d.diets["vegan"] == "unknown"
    assert d.diets["vegetarian"] == "yes"
    egg = OffEntry("Egg Noodles", contains=[OffEntry("Wheat Flour"), OffEntry("Salt")])
    assert run([egg]).diets["vegetarian"] == "unknown"


def test_a_named_hydrogenated_oil_is_both_that_oil_and_a_hydrogenated_fat() -> None:
    comp = set(run([OffEntry("Hydrogenated Palm Oil")]).composition)
    assert {"hydrogenated-palm-oil", "palm-oil", "palm-oil-group", "hydrogenated-fats"} <= comp
    comp = set(run([OffEntry("Hydrogenated Soyabean Oil")]).composition)
    assert {"hydrogenated-soybean-oil", "soybean-oil", "soy-group", "hydrogenated-fats"} <= comp
    assert "hydrogenated-fats" not in run([OffEntry("Palm Oil")]).composition


def test_a_flavour_name_under_a_flavouring_is_known() -> None:
    d = run([OffEntry("Sugar"), OffEntry("Flavours", contains=[OffEntry("Cola")])])
    assert d.label_status == "complete" and d.unrecognised == []
    # Only under a flavouring, and only names on the list: "Almond" is an allergen, "Levulose" a sugar.
    assert run([OffEntry("Spices", contains=[OffEntry("Cola")])]).label_status == "partial"
    assert run([OffEntry("Flavours", contains=[OffEntry("Levulose")])]).label_status == "partial"
    assert run([OffEntry("Flavours", contains=[OffEntry("Kesar Badam")])]).label_status == "partial"
    # A sweet usually made with milk keeps the label partial too.
    assert run([OffEntry("Flavours", contains=[OffEntry("Kulfi")])]).label_status == "partial"
