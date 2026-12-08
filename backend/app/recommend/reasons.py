"""Reasons for a recommendation, a comparison with the viewed product, and the rules a product breaks.

Every reason is built from the same stored facts as the score (composition, diet flags, goal states and
nutrient values), so it can be checked against the label. Wording never claims more than the label says:
an avoided ingredient is "not listed on the label", never "free of".
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from app.recommend.profile import GOAL_COLUMNS, RecProfile

ReasonKind = Literal["diet", "avoid", "prefer", "limit", "goal-met", "goal-missed"]
RuleKind = Literal["label", "diet", "avoid-ingredient", "avoid-text", "avoid-allergen", "avoid-trace"]

DIET_NAMES = {"vegetarian": "vegetarian", "eggetarian": "eggetarian", "vegan": "vegan", "jain": "Jain"}


@dataclass(frozen=True)
class GoalInfo:
    nutrient: str
    """Column holding the value."""
    unit: str
    good: str
    """Wording when the goal is met."""
    poor: str | None
    """Wording when the product is past the goal's "poor" level."""
    compare: str
    """Comparison wording, when this product is better than another."""
    lower_is_better: bool


GOALS: Mapping[str, GoalInfo] = {
    "low-sugar": GoalInfo("total_sugars_g", "g", "Low sugar", "High in sugar", "Less sugar", True),
    "low-sodium": GoalInfo("sodium_mg", "mg", "Low sodium", "High in sodium", "Less sodium", True),
    "low-sat-fat": GoalInfo("sat_fat_g", "g", "Low saturated fat", "High in saturated fat", "Less saturated fat", True),
    "high-protein": GoalInfo("protein_g", "g", "High protein", None, "More protein", False),
    "high-fibre": GoalInfo("fibre_g", "g", "High fibre", None, "More fibre", False),
}


@dataclass(frozen=True)
class Reason:
    kind: ReasonKind
    text: str
    term_id: str | None = None
    goal: str | None = None
    value: float | None = None
    other_value: float | None = None
    unit: str | None = None
    basis: str | None = None


@dataclass(frozen=True)
class BrokenRule:
    kind: RuleKind
    text: str
    term_id: str | None = None


def _num(value: float) -> str:
    return f"{value:g}" if abs(value) >= 10 or value == int(value) else f"{value:.1f}".rstrip("0").rstrip(".")


def _per(basis: str) -> str:
    return "per 100 ml" if basis == "100ml" else "per 100 g"


def _name(names: Mapping[str, str], term_id: str) -> str:
    return names.get(term_id, term_id)


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def reasons(row: Mapping[Any, Any], profile: RecProfile, names: Mapping[str, str]) -> list[Reason]:
    """Why an eligible product ranks where it does: diet fit, avoided terms, preferred and limited terms, goals."""
    composition = set(row["composition"])
    basis = row["nutrition_basis"]
    out: list[Reason] = []
    if profile.diet:
        out.append(Reason("diet", f"Fits your {DIET_NAMES[profile.diet]} diet: nothing on its label rules it out"))
    for term in profile.prefer:
        if term in composition:
            out.append(Reason("prefer", f"Contains {_name(names, term).lower()}, which you prefer", term_id=term))
    goal_reasons: list[Reason] = []
    missed: list[Reason] = []
    for goal in profile.goals:
        info, state, value = GOALS[goal], row[GOAL_COLUMNS[goal]], row[GOALS[goal].nutrient]
        if state is None or value is None or state == 0:
            continue  # unknown or neutral: it did not affect the rank
        amount = f"{_num(value)} {info.unit} {_per(basis)}"
        if state > 0:
            goal_reasons.append(
                Reason("goal-met", f"{info.good}: {amount}", goal=goal, value=value, unit=info.unit, basis=basis)
            )
        elif info.poor:
            missed.append(
                Reason("goal-missed", f"{info.poor}: {amount}", goal=goal, value=value, unit=info.unit, basis=basis)
            )
    out += goal_reasons
    for term in profile.avoid:
        out.append(Reason("avoid", f"{_cap(_name(names, term))} is not listed on the label", term_id=term))
    for term in profile.limit:
        if term in composition:
            out.append(Reason("limit", f"Contains {_name(names, term).lower()}, which you limit", term_id=term))
    return out + missed


def comparison(
    alt: Mapping[Any, Any], viewed: Mapping[Any, Any], profile: RecProfile, names: Mapping[str, str]
) -> list[Reason]:
    """Why an alternative is a better choice than the viewed product, using values from both labels."""
    out: list[Reason] = []
    alt_comp, viewed_comp = set(alt["composition"]), set(viewed["composition"])
    for term in profile.prefer:
        if term in alt_comp and term not in viewed_comp:
            out.append(Reason("prefer", f"Contains {_name(names, term).lower()}, which you prefer", term_id=term))
    same_basis = alt["nutrition_basis"] == viewed["nutrition_basis"]
    for goal in profile.goals:
        info = GOALS[goal]
        a, v = alt[info.nutrient], viewed[info.nutrient]
        if a is None or v is None or not same_basis:
            continue
        better = a < v if info.lower_is_better else a > v
        if better:
            text = f"{info.compare}: {_num(a)} {info.unit} vs {_num(v)} {info.unit} {_per(alt['nutrition_basis'])}"
            out.append(
                Reason(
                    "goal-met", text, goal=goal, value=a, other_value=v, unit=info.unit, basis=alt["nutrition_basis"]
                )
            )
    for term in profile.limit:
        if term in viewed_comp and term not in alt_comp:
            out.append(
                Reason("limit", f"{_cap(_name(names, term))} is not listed on its label, which you limit", term_id=term)
            )
    if profile.diet and viewed[f"diet_{profile.diet}"] != "yes":
        out.append(Reason("diet", f"Fits your {DIET_NAMES[profile.diet]} diet: nothing on its label rules it out"))
    return out


def broken_rules(row: Mapping[Any, Any], profile: RecProfile, names: Mapping[str, str]) -> list[BrokenRule]:
    """The hard rules a product breaks for this profile (empty when it is eligible)."""
    out: list[BrokenRule] = []
    status = row["label_status"]
    if status == "missing":
        out.append(BrokenRule("label", "Its ingredient list is missing, so it can't be checked"))
    elif status == "partial":
        out.append(
            BrokenRule("label", "Some ingredients on its label weren't recognised, so it can't be fully checked")
        )
    if profile.diet:
        diet = DIET_NAMES[profile.diet]
        flag = row[f"diet_{profile.diet}"]
        if flag == "no":
            out.append(BrokenRule("diet", f"Not {diet}: its label lists an ingredient your diet rules out"))
        elif flag == "unknown":
            out.append(BrokenRule("diet", f"Can't tell from its label whether it is {diet}"))
    composition, hits = set(row["composition"]), set(row["text_hits"])
    allergens, traces = set(row["allergens"]), set(row["traces"])
    for term in profile.avoid:
        name = _name(names, term)
        if term in composition:
            out.append(BrokenRule("avoid-ingredient", f"Lists {name.lower()}, which you avoid", term))
        elif term in hits:
            out.append(
                BrokenRule("avoid-text", f"An unrecognised ingredient mentions {name.lower()}, which you avoid", term)
            )
        if term in allergens and term not in composition:
            out.append(BrokenRule("avoid-allergen", f"Declares {name.lower()} as an allergen", term))
        if term in traces:
            out.append(BrokenRule("avoid-trace", f"May contain {name.lower()}", term))
    return out
