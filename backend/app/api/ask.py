"""Ask: a plain-language request turned into filters by a local model; products from the catalog only.

The request text goes to the model service and nowhere else: it is not stored, and not logged (the access log
has method, path and status only). Nothing here writes to the database.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import Field, field_validator

from app.api import schemas as s
from app.api.catalog import PRIVATE, Filters, _known_terms, search, shelves
from app.api.deps import Conn
from app.api.errors import ApiError
from app.api.profiles import OptionalProfileId, rec_profile
from app.ask.ollama import AskUnavailable, Interpreter
from app.ask.resolve import Resolved, name_lookup, resolve
from app.ask.schema import fewer_additives_terms
from app.domain.match import NUTRIENT_BOUNDS
from app.recommend.profile import RecProfile

router = APIRouter()

MAX_REQUEST = 500
ASK_LIMIT = 20
MAX_LIMIT = 100

Diet = Literal["vegetarian", "eggetarian", "vegan", "jain"]


class AskRequest(s.Model):
    query: str = Field(min_length=1, max_length=MAX_REQUEST, description="The request in plain language")

    @field_validator("query")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("The request is empty")
        return value


class AskFilters(s.Model):
    """An interpretation with names already resolved to term ids. Every part maps to a browse filter or a
    preference field."""

    shelf: str | None = None
    include: list[str] = Field(default_factory=list, description="Term ids every product must contain")
    avoid: list[str] = Field(default_factory=list, description="Term ids no product may contain")
    prefer: list[str] = Field(default_factory=list, description="Term ids that raise the score")
    limit: list[str] = Field(default_factory=list, description="Term ids that lower the score")
    nutrients: dict[str, float] = Field(
        default_factory=dict, description="Nutrient thresholds by query-parameter name, e.g. protein_min"
    )
    diet: Diet | None = None
    fewer_additives: bool = False

    @field_validator("nutrients")
    @classmethod
    def _bounds(cls, value: dict[str, float]) -> dict[str, float]:
        for name, bound in value.items():
            if name not in NUTRIENT_BOUNDS:
                raise ValueError(f'"{name}" is not a nutrient threshold')
            if bound < 0:
                raise ValueError(f'"{name}" must not be negative')
        return value


class AskResults(s.Model):
    results: s.ProductPage
    recommended: bool
    """Ordered by the recommendation engine (with reasons); otherwise by name."""
    saved_preferences_applied: bool
    """The saved diet or avoided ingredients were applied as hard rules."""


class AskResponse(AskResults):
    interpretation: AskFilters
    not_understood: list[str]
    """Parts of the request that no filter could express, and ingredient names not in the vocabulary."""


class AskResultsRequest(s.Model):
    interpretation: AskFilters
    limit: int = Field(default=ASK_LIMIT, ge=1, le=MAX_LIMIT)
    offset: int = Field(default=0, ge=0)


class AskStatus(s.Model):
    enabled: bool
    model: str | None


_UNAVAILABLE = ApiError(503, "ask-unavailable", "AI search is unavailable right now. Use Browse to set filters.")


def _interpreter(request: Request) -> Interpreter | None:
    return request.app.state.interpreter


@router.get("/ask/status", response_model=AskStatus, summary="Whether AI search is on (never calls the model)")
def ask_status(request: Request) -> AskStatus:
    interpreter = _interpreter(request)
    return AskStatus(enabled=interpreter is not None, model=interpreter.model if interpreter else None)


@router.post(
    "/ask",
    response_model=AskResponse,
    summary="Interpret a request into filters and return the first page of matching products",
    responses={503: {"description": "AI search is off, or the model did not answer"}},
)
def ask(
    conn: Conn, request: Request, response: Response, body: AskRequest, profile_id: OptionalProfileId
) -> AskResponse:
    response.headers["Cache-Control"] = PRIVATE
    interpreter = _interpreter(request)
    if interpreter is None:
        raise _UNAVAILABLE
    try:
        interpretation = interpreter.interpret(body.query)
    except AskUnavailable:
        raise _UNAVAILABLE from None
    resolved = resolve(interpretation, name_lookup(conn))
    filters = _filters(resolved)
    results = _results(conn, profile_id, filters, ASK_LIMIT, 0)
    return AskResponse(
        interpretation=filters,
        not_understood=resolved.not_understood,
        results=results.results,
        recommended=results.recommended,
        saved_preferences_applied=results.saved_preferences_applied,
    )


@router.post("/ask/results", response_model=AskResults, summary="Products for an edited interpretation (no model)")
def ask_results(conn: Conn, response: Response, body: AskResultsRequest, profile_id: OptionalProfileId) -> AskResults:
    response.headers["Cache-Control"] = PRIVATE
    return _results(conn, profile_id, body.interpretation, body.limit, body.offset)


def _filters(r: Resolved) -> AskFilters:
    return AskFilters(
        shelf=r.shelf,
        include=r.include,
        avoid=r.avoid,
        prefer=r.prefer,
        limit=r.limit,
        nutrients=r.nutrients,
        diet=r.diet,  # type: ignore[arg-type]
        fewer_additives=r.fewer_additives,
    )


def _results(conn: Conn, profile_id: OptionalProfileId, a: AskFilters, limit: int, offset: int) -> AskResults:
    """design, "Results reuse the engine through a merged one-off profile". Avoid is both a search exclusion
    (as on the browse page) and a hard rule. Without a diet, saved Avoid terms or soft preferences, products come
    by name, as Browse lists them; otherwise in recommended order for the merged profile."""
    known = _known_terms(conn, [*a.include, *a.avoid, *a.prefer, *a.limit])
    ignored = [x for x in dict.fromkeys([*a.include, *a.avoid, *a.prefer, *a.limit]) if x not in known]
    avoid = [x for x in a.avoid if x in known]
    additives: list[str] = fewer_additives_terms() if a.fewer_additives else []
    exclude = list(dict.fromkeys([*avoid, *additives]))
    shelf_ok = a.shelf in {x.id for x in shelves()}
    f = Filters(
        include=[x for x in a.include if x in known and x not in exclude],
        exclude=exclude,
        shelf=a.shelf if shelf_ok else None,
        nutrients=dict(a.nutrients),
    )
    saved = rec_profile(conn, profile_id)
    one_off = RecProfile(
        diet=a.diet,
        avoid=tuple(avoid),
        limit=tuple(x for x in a.limit if x in known),
        prefer=tuple(x for x in a.prefer if x in known),
    )
    merged = RecProfile.merge(saved, one_off)
    saved_rules = saved is not None and bool(saved.diet or saved.avoid)
    recommended = merged.has_soft_preferences or merged.diet is not None or saved_rules
    page = search(conn, f, limit, offset, merged if recommended else None)
    page.ignored_terms = ignored
    page.ignored_shelf = None if shelf_ok or a.shelf is None else a.shelf
    return AskResults(results=page, recommended=recommended, saved_preferences_applied=saved_rules)
