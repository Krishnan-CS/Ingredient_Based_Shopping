"""Facts derived from a resolved product (design.md, decisions 4, 6 and 8).

Label status, composition, text hits, allergens and traces, diet flags and nutrition-goal states. All of it
depends only on the product and the vocabulary, so it is computed once at load time.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from app.domain.diet import Diet, DietValue, LabelStatus, diet_flags, origin_concerns
from app.domain.normalize import normalize, normalize_label_text
from app.domain.types import TermId, Vocabulary
from app.ingest.resolve import ResolvedEntry, walk

Goal = Literal["low-sugar", "low-sodium", "low-sat-fat", "high-protein", "high-fibre"]
GOALS: tuple[Goal, ...] = ("low-sugar", "low-sodium", "low-sat-fat", "high-protein", "high-fibre")
GoalState = int | None
"""+1 good, -1 poor, 0 neither, None when the nutrient is unknown."""


# ---------------------------------------------------------------------------
# Nutrition goals. Per 100 g, or per 100 ml for drinks. "Good" follows the FSSAI (Advertising and Claims)
# Regulations 2018 "low"/"high" claim levels; "poor" follows the UK front-of-pack "high" levels.


@dataclass(frozen=True)
class LowerIsBetter:
    nutrient: str
    good: tuple[float, float]
    """At most this is good: (solid, drink)."""
    poor: tuple[float, float]
    """More than this is poor: (solid, drink)."""


LOW_GOALS: Mapping[Goal, LowerIsBetter] = {
    "low-sugar": LowerIsBetter("totalSugarsG", good=(5, 2.5), poor=(22.5, 11.25)),
    "low-sodium": LowerIsBetter("sodiumMg", good=(120, 120), poor=(600, 300)),
    "low-sat-fat": LowerIsBetter("satFatG", good=(1.5, 0.75), poor=(5, 2.5)),
}
HIGH_PROTEIN_SHARE = 0.20
"""Good when protein gives at least 20 % of energy (4 kcal per g of protein). No "poor" level."""
HIGH_FIBRE_PER_100 = 6.0
HIGH_FIBRE_PER_100_KCAL = 3.0
"""Good with at least 6 g per 100 g (or ml), or at least 3 g per 100 kcal. No "poor" level."""


def goal_state(goal: Goal, nutrition: Mapping[str, Any], drink: bool) -> GoalState:
    if goal in LOW_GOALS:
        rule = LOW_GOALS[goal]
        value = nutrition.get(rule.nutrient)
        if value is None:
            return None
        i = 1 if drink else 0
        if value <= rule.good[i]:
            return 1
        return -1 if value > rule.poor[i] else 0
    energy = nutrition.get("energyKcal")
    if goal == "high-protein":
        protein = nutrition.get("proteinG")
        if protein is None or energy is None or energy <= 0:
            return None
        return 1 if protein * 4 / energy >= HIGH_PROTEIN_SHARE else 0
    # high-fibre
    fibre = nutrition.get("fibreG")
    if fibre is None:
        return None
    if fibre >= HIGH_FIBRE_PER_100:
        return 1
    if energy is not None and energy > 0 and fibre * 100 / energy >= HIGH_FIBRE_PER_100_KCAL:
        return 1
    return 0


def goal_states(nutrition: Mapping[str, Any], drink: bool) -> dict[Goal, GoalState]:
    return {g: goal_state(g, nutrition, drink) for g in GOALS}


# ---------------------------------------------------------------------------
# Text hits: excluded names that appear inside unrecognised label text.


class TextMatcher:
    """Finds vocabulary names and synonyms as whole-word phrases in normalised label text.

    Phrases are indexed by their first word, so each text is scanned once rather than once per phrase.
    """

    def __init__(self, vocabulary: Vocabulary) -> None:
        by_first: dict[str, dict[tuple[str, ...], set[TermId]]] = {}
        for term in vocabulary.terms.values():
            for name in (term.name, *term.synonyms):
                words = tuple(normalize(name).split())
                if words:
                    by_first.setdefault(words[0], {}).setdefault(words, set()).add(term.id)
        self._by_first = by_first
        self._vocabulary = vocabulary

    def hits(self, texts: Iterable[str]) -> set[TermId]:
        found: set[TermId] = set()
        for text in texts:
            words = normalize_label_text(text).split()
            for i, word in enumerate(words):
                for phrase, terms in self._by_first.get(word, {}).items():
                    if tuple(words[i : i + len(phrase)]) == phrase:
                        found |= terms
        return with_groups(found, self._vocabulary)


def with_groups(term_ids: Iterable[TermId], vocabulary: Vocabulary) -> set[TermId]:
    out = set(term_ids)
    for t in list(out):
        out.update(vocabulary.groups_of.get(t, ()))
    return out


# ---------------------------------------------------------------------------


@dataclass
class Derived:
    label_status: LabelStatus
    composition: list[TermId]
    text_hits: list[TermId]
    allergens: list[TermId]
    traces: list[TermId]
    diets: dict[Diet, DietValue]
    diet_disagreements: list[Diet]
    goals: dict[Goal, GoalState]
    unrecognised: list[dict[str, object]]
    """Label position (indices from the top level down), text and OFF id of each unrecognised entry."""
    unmapped_allergen_tags: list[str] = field(default_factory=list)


def _positions(
    entries: Sequence[ResolvedEntry], prefix: tuple[int, ...] = (), parent: TermId | None = None
) -> Iterator[tuple[tuple[int, ...], ResolvedEntry, TermId | None]]:
    """Every entry with its label position and the term its parent entry resolved to."""
    for i, e in enumerate(entries):
        yield (*prefix, i), e, parent
        yield from _positions(e.contains, (*prefix, i), e.id)


FLAVOURING: TermId = "flavouring"
# Names of a taste under a flavouring entry: "Flavours (Cola)", "Artificial (Butterscotch) Flavouring Substances".
# They say what it tastes of, not what is in it. Only this list counts: a name with an animal or allergen word
# ("chicken", "almond", "milk", "kesar badam") stays unrecognised, and so does a substance OFF nested under
# flavours ("levulose", "brahmi"). The qualifiers are pieces of "Natural and Nature Identical Flavouring".
FLAVOUR_NAMES = frozenset(
    normalize_label_text(n)
    for n in (
        "cola", "rose", "kulfi", "butterscotch", "butter scotch", "tutti frutti", "cappuccino", "khus", "paan",
        "red velvet", "waffle cone", "cookie", "custard", "tiramisu", "brownie", "tandoori", "peppermint",
        "creamy vanilla", "mix fruit", "mixfruit", "lemon lime", "cream caramel", "kesar elaichi", "kesar pista",
        "identical", "natural identical", "natural and nature", "nature identical and natural",
    )
)  # fmt: skip


def _flavour_name(e: ResolvedEntry, parent: TermId | None) -> bool:
    return parent == FLAVOURING and e.id is None and not e.contains and normalize_label_text(e.text) in FLAVOUR_NAMES


def known(e: ResolvedEntry, parent: TermId | None = None) -> bool:
    """Every part of it is known: recognised (with known parts, if any), or a compound whose parts are all known.
    "Dark Chocolate Paste (sugar, cocoa solids)" tells us what it is made of though its name is not in the
    vocabulary. A flavour's name under a flavouring ("Flavours (Cola)") is known too, though not recognised."""
    if _flavour_name(e, parent):
        return True
    return (e.id is not None or bool(e.contains)) and all(known(c, e.id) for c in e.contains)


def label_status(entries: Sequence[ResolvedEntry] | None) -> LabelStatus:
    if not entries:
        return "missing"
    return "complete" if all(known(e) for e in entries) else "partial"


def map_tags(tags: Iterable[str], vocabulary: Vocabulary) -> tuple[set[TermId], list[str]]:
    """OFF allergen tags → our terms (with their groups); also returns the tags we could not map."""
    terms: set[TermId] = set()
    unmapped: list[str] = []
    for tag in tags:
        term = vocabulary.off_allergen_lookup.get(tag) or vocabulary.off_lookup.get(tag)
        if term is None:
            unmapped.append(tag)
        else:
            terms.add(term)
    return with_groups(terms, vocabulary), unmapped


def derive(
    entries: Sequence[ResolvedEntry] | None,
    nutrition: Mapping[str, Any],
    allergen_tags: Iterable[str],
    trace_tags: Iterable[str],
    analysis_tags: Iterable[str],
    vocabulary: Vocabulary,
    matcher: TextMatcher,
    diet_marks: Iterable[str] = (),
) -> Derived:
    status = label_status(entries)
    resolved = [e for e in walk(entries or ()) if e.id is not None]
    composition = with_groups((e.id for e in resolved if e.id is not None), vocabulary)
    unrecognised = [
        {"position": list(pos), "text": e.text, "offId": e.off_id}
        for pos, e, parent in _positions(entries or ())
        if e.id is None and not known(e, parent)
    ]
    # The names of known compounds are searched too: "Dark Chocolate Paste" still names chocolate.
    text_hits = matcher.hits(e.text for e in walk(entries or ()) if e.id is None)
    # What those names mention keeps a diet "unknown": "Cheese Seasoning (Salt, Spices)" lists no milk, but names it.
    named = matcher.hits(e.text for _, e, parent in _positions(entries or ()) if e.id is None and known(e, parent))
    allergens, unmapped_a = map_tags(allergen_tags, vocabulary)
    # "May contain" is kept apart: never part of the composition.
    traces, unmapped_t = map_tags(trace_tags, vocabulary)
    origins = origin_concerns(
        (
            (e.id, " ".join([e.text, *(c.text for c in walk(e.contains))]), bool(e.contains))
            for e in resolved
            if e.id is not None
        ),
        vocabulary,
    )
    diet = diet_flags(composition, status, analysis_tags, origins, diet_marks, named)
    drink = nutrition.get("basis") == "100ml"
    return Derived(
        label_status=status,
        composition=sorted(composition),
        text_hits=sorted(text_hits - composition),
        allergens=sorted(allergens),
        traces=sorted(traces),
        diets=diet.flags,
        diet_disagreements=diet.disagreements,
        goals=goal_states(nutrition, drink),
        unrecognised=unrecognised,
        unmapped_allergen_tags=sorted(set(unmapped_a) | set(unmapped_t)),
    )
