"""Ingredient resolution against the real vocabulary and a slice of the real OFF taxonomy."""

from __future__ import annotations

from app.domain.vocabulary import build_vocabulary
from app.ingest.off_map import OffEntry
from app.ingest.resolve import resolve_entries, resolve_entry

from .test_vectors import REAL_VOCABULARY

# Parents as in OFF's ingredients taxonomy (checked 2026-12-08), plus invented children for the walk.
TAXONOMY = {
    "en:palm-olein": ["en:palm-oil"],
    "en:refined-palmolein-oil": ["en:palm-olein"],
    "en:avocado-oil": ["en:vegetable-oil"],
    "en:vegetable-oil": ["en:vegetable-oil-and-fat"],
    "en:peanut": ["en:nut"],
    "en:e476": [],
    "en:x-level-1": ["en:palm-oil"],
    "en:x-level-3": ["en:x-level-2"],
    "en:x-level-2": ["en:x-level-1b"],
    "en:x-level-1b": ["en:palm-oil"],
    "en:x-level-4": ["en:x-level-3"],
}


def resolve(text: str, off_id: str | None = None, explicit: str | None = None, contains=()):
    return resolve_entry(
        OffEntry(text=text, off_id=off_id, contains=list(contains), explicit_id=explicit), REAL_VOCABULARY, TAXONOMY
    )


def test_palmolein_oil_by_synonym() -> None:
    r = resolve("Palmolein Oil", "en:palm-olein")
    assert (r.id, r.via) == ("palm-oil", "synonym")


def test_palm_olein_through_the_taxonomy_when_no_synonym_matches() -> None:
    r = resolve("Edible Oil (Palm Olein Fraction)", "en:palm-olein")
    assert (r.id, r.via) == ("palm-oil", "taxonomy")


def test_child_of_a_mapped_id_through_the_parent_walk() -> None:
    r = resolve("Double-fractionated olein", "en:x-level-1")
    assert (r.id, r.via) == ("palm-oil", "parent")


def test_parent_walk_is_capped_at_three_levels() -> None:
    assert resolve("deep", "en:x-level-3").id == "palm-oil"  # x-level-2 → x-level-1b → palm-oil: 3 levels
    assert resolve("deeper", "en:x-level-4").id is None


def test_vegetable_oil_is_not_generalised() -> None:
    # Avocado oil (not in the vocabulary) has only the stop-listed "vegetable oil" as parent: it stays
    # unrecognised rather than becoming "vegetable oil (unspecified)" or any specific oil.
    r = resolve("Avocado oil", "en:avocado-oil")
    assert r.id is None
    # A label that literally says vegetable oil still resolves to the unspecified term.
    assert resolve("Edible Vegetable Oil", "en:vegetable-oil").id == "vegetable-oil"


def test_hindi_entry_resolves_through_its_taxonomy_id() -> None:
    r = resolve("मूंगफली", "en:peanut")
    assert (r.id, r.text) == ("peanuts", "मूंगफली")


def test_additive_code_resolves() -> None:
    """improve-browsing: additives are in the vocabulary, by INS/E number and by OFF id."""
    assert resolve("INS 476", "en:e476").id == "e476"
    assert resolve("E 476").id == "e476"


def test_unknown_entry_stays_unrecognised() -> None:
    r = resolve("Sorghum syrup solids", "en:sorghum-syrup-solids")
    assert r.id is None and r.via is None and r.text == "Sorghum syrup solids"


def test_override_id_wins() -> None:
    r = resolve("Lodised salt", explicit="salt")
    assert (r.id, r.via) == ("salt", "override")
    # An override naming a group or an unknown id is ignored, so the entry falls through.
    assert resolve("Lodised salt", explicit="additives").via is None


def test_sub_entries_resolve_too() -> None:
    r = resolve("Spices (Chilli, INS 476)", "en:spice", contains=[OffEntry("Chilli"), OffEntry("INS 476", "en:e476")])
    assert r.id == "spices"  # by the compound's head
    assert [c.id for c in r.contains] == ["chilli", "e476"]


def test_stop_list_comes_from_the_vocabulary() -> None:
    vocabulary, errors = build_vocabulary(
        {
            "ingredients": [{"id": "palm-oil", "name": "Palm oil", "offIds": ["en:palm-oil"]}],
            "groups": [],
            "offStopList": ["en:palm-oil"],
        }
    )
    assert not errors
    # Stop-listed ids are still mapped directly, but the walk will not climb to them.
    assert resolve_entry(OffEntry("palm", "en:palm-oil"), vocabulary, TAXONOMY).id == "palm-oil"
    assert resolve_entry(OffEntry("olein", "en:palm-olein"), vocabulary, TAXONOMY).id is None


def test_processing_words_are_put_back_before_resolving() -> None:
    # OFF's parser moves "Leaves" out of "Curry Leaves" and "Solids" out of "Milk Solids".
    def term(text: str, processing: str) -> str | None:
        return resolve_entry(OffEntry(text, processing=processing), REAL_VOCABULARY, {}).id

    assert term("Curry", "en:leaf") == "curry-leaves"
    assert term("Curry", "en:leaf,en:dried") == "curry-leaves"
    assert term("Milk", "en:solids") == "milk-solids"
    assert term("Nut", "en:ground") == "peanuts"
    assert term("Edible Vegetable Fat", "en:hydrogenated") == "hydrogenated-vegetable-fat"
    # No synonym for the rebuilt text: the text alone, as before.
    assert term("Cumin", "en:whole") == "cumin"


def test_curry_alone_is_not_curry_leaves() -> None:
    assert resolve_entry(OffEntry("Curry"), REAL_VOCABULARY, {}).id is None


def _resolved(*texts: str) -> list[tuple[str, str | None]]:
    return [(e.text, e.id) for e in resolve_entries([OffEntry(t) for t in texts], REAL_VOCABULARY, {})]


def test_a_list_left_whole_is_split_when_every_part_is_known() -> None:
    assert _resolved("627 and 631") == [("627", "e627"), ("631", "e631")]
    assert _resolved("Sugar. Cocoa Solids") == [("Sugar", "sugar"), ("Cocoa Solids", "cocoa-solids")]
    assert _resolved("508 & 412") == [("508", "e508"), ("412", "e412")]


def test_a_list_with_an_unknown_part_or_an_advisory_is_kept_whole() -> None:
    assert _resolved("Mono and Diglycerides") == [("Mono and Diglycerides", "e471")]  # a name, not a list
    assert _resolved("Sugar and Kokum") == [("Sugar and Kokum", None)]
    assert _resolved("Milk and Kokum") == [("Milk and Kokum", None)]
    assert _resolved("may contain wheat and soy") == [("may contain wheat and soy", None)]


def test_a_stated_source_or_a_class_and_code_resolves() -> None:
    def term(text: str) -> str | None:
        return resolve_entry(OffEntry(text), REAL_VOCABULARY, {}).id

    assert term("from Soyabean") == "soy"
    assert term("from palm oil") == "palm-oil"
    assert term("Acidity Regulator-330") == "e330"
    assert term("Flavour enhancer 627") == "e627"
    assert term("Colour (E150d)") == "e150d"
    # Not a class name: a lost comma, left unrecognised.
    assert term("Sugar 500") is None
    assert term("from kokum") is None


def test_specific_terms_win_over_broad_parents() -> None:
    taxonomy = {"en:black-cardamom": ["en:cardamom"], "en:capsicum-extract": ["en:e160c"]}
    got = resolve_entries(
        [OffEntry("Black Cardamom", "en:black-cardamom"), OffEntry("Capsicum Extract", "en:capsicum-extract")],
        REAL_VOCABULARY,
        taxonomy,
    )
    assert [e.id for e in got] == ["black-cardamom", "capsicum-extract"]
    # Named for what it is, but still counted as the colour E160c (with its groups) to keep filters cautious.
    assert {"e160c", "natural-colours", "additives"} <= set(REAL_VOCABULARY.groups_of["capsicum-extract"])
    words = [OffEntry(t) for t in ("Rice Bran", "Seasoning Oil", "Dextrin", "Topping")]
    assert [e.id for e in resolve_entries(words, REAL_VOCABULARY, {})] == ["rice-bran", "vegetable-oil", "e1400", None]
