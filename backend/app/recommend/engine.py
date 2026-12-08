"""Eligibility (recommendations, "Hard rules are never broken") and the score, as SQL expressions."""

from __future__ import annotations

from typing import Any

from sqlalchemy import ColumnElement, and_, case, func, literal, or_, true

from app.db import tables as t
from app.recommend import weights
from app.recommend.profile import GOAL_COLUMNS, RecProfile

P = t.product.c
F = t.product_features.c
JOINED = t.product.join(t.product_features, F.product_id == P.id)


def eligible(profile: RecProfile) -> ColumnElement[bool]:
    """Complete label; "yes" for the diet when one is set; no Avoid term in the composition, in unrecognised
    text, in declared allergens or in "may contain"."""
    conditions: list[ColumnElement[bool]] = [F.eligible_base.is_(True)]
    if profile.diet:
        conditions.append(getattr(P, f"diet_{profile.diet}") == "yes")
    if profile.avoid:
        avoid = list(profile.avoid)
        conditions.append(
            ~or_(
                P.composition.overlap(avoid),
                P.text_hits.overlap(avoid),
                P.allergens.overlap(avoid),
                P.traces.overlap(avoid),
            )
        )
    return and_(true(), *conditions)


def score(profile: RecProfile) -> ColumnElement[int]:
    parts: list[ColumnElement[int]] = []
    parts += [case((P.composition.contains([term]), weights.PREFER), else_=0) for term in profile.prefer]
    parts += [case((P.composition.contains([term]), weights.LIMIT), else_=0) for term in profile.limit]
    parts += [func.coalesce(getattr(F, GOAL_COLUMNS[goal]), 0) * weights.GOAL for goal in profile.goals]
    total: ColumnElement[int] = literal(0)
    for part in parts:
        total = total + part
    return total


def order_by(score_expr: ColumnElement[int]) -> list[ColumnElement[Any]]:
    """Score, then lower NOVA group (unknown last), then higher popularity, then name, then id."""
    return [
        score_expr.desc(),
        P.nova_group.asc().nulls_last(),
        P.popularity.desc().nulls_last(),
        P.name.asc(),
        P.id.asc(),
    ]
