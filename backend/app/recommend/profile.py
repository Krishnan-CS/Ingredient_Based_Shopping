"""The parts of a preference profile that recommendations use."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.domain.diet import Diet

GOAL_COLUMNS = {
    "low-sugar": "goal_low_sugar",
    "low-sodium": "goal_low_sodium",
    "low-sat-fat": "goal_low_sat_fat",
    "high-protein": "goal_high_protein",
    "high-fibre": "goal_high_fibre",
}


@dataclass(frozen=True)
class RecProfile:
    diet: Diet | None = None
    avoid: tuple[str, ...] = ()
    limit: tuple[str, ...] = ()
    prefer: tuple[str, ...] = ()
    goals: tuple[str, ...] = field(default=())

    @property
    def has_preferences(self) -> bool:
        return bool(self.diet or self.avoid or self.limit or self.prefer or self.goals)

    @property
    def has_soft_preferences(self) -> bool:
        return bool(self.limit or self.prefer or self.goals)

    @classmethod
    def merge(cls, saved: RecProfile | None, one_off: RecProfile) -> RecProfile:
        """recommendations, "One-off preferences for a single request". The saved diet and Avoid are hard rules
        and the request's Avoid is added to them; the request's diet applies only without a saved one; Prefer,
        Limit and goals come from the request. Nothing is stored."""
        if saved is None:
            return one_off
        avoid = tuple(dict.fromkeys((*saved.avoid, *one_off.avoid)))
        return cls(
            diet=saved.diet or one_off.diet,
            avoid=avoid,
            limit=tuple(x for x in one_off.limit if x not in avoid),
            prefer=tuple(x for x in one_off.prefer if x not in avoid),
            goals=one_off.goals,
        )

    @classmethod
    def from_preferences(
        cls, diet: str | None, avoid: list[str], limit: list[str], prefer: list[str], goals: list[str]
    ) -> RecProfile:
        return cls(
            diet=None if diet in (None, "none") else diet,  # type: ignore[arg-type]
            avoid=tuple(avoid),
            limit=tuple(limit),
            prefer=tuple(prefer),
            goals=tuple(g for g in goals if g in GOAL_COLUMNS),
        )
