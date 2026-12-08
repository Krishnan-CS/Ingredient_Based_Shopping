"""Read-only catalog routes: filtered search, product detail, vocabulary."""

from __future__ import annotations

from collections import defaultdict
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Request, Response
from sqlalchemy import ColumnElement, Connection, RowMapping, func, or_, select

from app.api import schemas as s
from app.api.deps import Conn
from app.api.errors import ApiError
from app.api.profiles import OptionalProfileId, rec_profile
from app.db import tables as t
from app.recommend import engine, weights
from app.recommend.profile import GOAL_COLUMNS, RecProfile
from app.recommend.reasons import broken_rules, comparison, reasons

router = APIRouter()

DEFAULT_LIMIT = 50
MAX_LIMIT = 100
UNKNOWN_BRAND = "Unknown brand"
OTHER_CATEGORY = "Other"


def _split(value: str | None) -> list[str]:
    if not value:
        return []
    seen: dict[str, None] = {}
    for part in value.split(","):
        part = part.strip()
        if part:
            seen[part] = None
    return list(seen)


def _known_terms(conn: Connection, ids: list[str]) -> set[str]:
    if not ids:
        return set()
    return set(conn.execute(select(t.term.c.id).where(t.term.c.id.in_(ids))).scalars())


@router.get("/products", response_model=s.ProductPage, summary="Products matching include/exclude lists")
def search_products(
    conn: Conn,
    response: Response,
    include: Annotated[
        str | None, Query(alias="in", description="Comma-separated term ids; all must be contained")
    ] = None,
    exclude: Annotated[
        str | None, Query(alias="ex", description="Comma-separated term ids; none may be contained")
    ] = None,
    complete: Annotated[
        bool, Query(description="Only products whose label status is complete (every ingredient recognised)")
    ] = False,
    limit: Annotated[int, Query(ge=1, description=f"Page size; at most {MAX_LIMIT}")] = DEFAULT_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
    order: Annotated[
        Literal["name", "recommended"],
        Query(description="recommended: only products eligible for your profile, by score (needs a profile token)"),
    ] = "name",
    profile_id: OptionalProfileId = None,
) -> s.ProductPage:
    limit = min(limit, MAX_LIMIT)
    inc, exc = _split(include), _split(exclude)
    known = _known_terms(conn, inc + exc)
    ignored = [x for x in inc + exc if x not in known]
    inc = [x for x in inc if x in known]
    exc = [x for x in exc if x in known]

    where = filter_clause(inc, exc, complete)

    if order == "recommended":
        profile = _require_preferences(conn, profile_id)
        response.headers["Cache-Control"] = PRIVATE
        return _recommended(conn, profile, where, limit, offset, ignored)

    total = conn.execute(select(func.count()).select_from(t.product).where(*where)).scalar_one()
    rows = (
        conn.execute(
            select(t.product).where(*where).order_by(t.product.c.name, t.product.c.id).limit(limit).offset(offset)
        )
        .mappings()
        .all()
    )
    items = _with_offers(conn, rows)
    next_offset = offset + limit if offset + limit < total else None
    return s.ProductPage(
        items=items, total=total, limit=limit, offset=offset, next_offset=next_offset, ignored_terms=ignored
    )


def filter_clause(inc: list[str], exc: list[str], complete_only: bool) -> list[ColumnElement[bool]]:
    """ingredient-search, "Include and exclude filtering": containment is judged on recognised ingredients
    only; a missing label never passes a filter; an excluded name in unrecognised text fails the product."""
    p = t.product.c
    where: list[ColumnElement[bool]] = []
    if inc or exc:
        where.append(p.label_status != "missing")
    if inc:
        where.append(p.composition.contains(inc))
    if exc:
        where.append(~or_(p.composition.overlap(exc), p.text_hits.overlap(exc)))
    if complete_only:
        where.append(p.label_status == "complete")
    return where


PRIVATE = "private, no-store"
_FEATURES = [getattr(t.product_features.c, c) for c in GOAL_COLUMNS.values()]


def _require_preferences(conn: Connection, profile_id: Any) -> RecProfile:
    profile = rec_profile(conn, profile_id)
    if profile is None or not profile.has_preferences:
        raise ApiError(
            409,
            "preferences-required",
            "Recommendations need a profile with at least one preference. Set your preferences to enable them.",
        )
    return profile


def _names(conn: Connection) -> dict[str, str]:
    return {term_id: name for term_id, name in conn.execute(select(t.term.c.id, t.term.c.name))}


def _recommended(
    conn: Connection, profile: RecProfile, where: list[ColumnElement[bool]], limit: int, offset: int, ignored: list[str]
) -> s.ProductPage:
    """recommendations, "Recommended order within a search": eligible products only, by score; the products that
    match the search but break a hard rule are counted as left out."""
    eligible, score = engine.eligible(profile), engine.score(profile)
    matches, total = conn.execute(
        select(func.count(), func.count().filter(eligible)).select_from(engine.JOINED).where(*where)
    ).one()
    rows = (
        conn.execute(
            select(t.product, *_FEATURES, score.label("score"))
            .select_from(engine.JOINED)
            .where(*where, eligible)
            .order_by(*engine.order_by(score))
            .limit(limit)
            .offset(offset)
        )
        .mappings()
        .all()
    )
    names = _names(conn)
    items = _with_offers(conn, rows)
    for item, row in zip(items, rows, strict=True):
        item.recommendation = s.Recommendation(score=row["score"], reasons=_reasons(reasons(row, profile, names)))
    next_offset = offset + limit if offset + limit < total else None
    return s.ProductPage(
        items=items,
        total=total,
        limit=limit,
        offset=offset,
        next_offset=next_offset,
        ignored_terms=ignored,
        left_out=matches - total,
    )


def _reasons(items: list[Any]) -> list[s.Reason]:
    return [s.Reason.model_validate(r, from_attributes=True) for r in items]


@router.get("/products/{product_id}", response_model=s.Product, summary="One product with all its fields")
def get_product(conn: Conn, product_id: str, profile_id: OptionalProfileId, response: Response) -> s.Product:
    row = conn.execute(select(t.product).where(t.product.c.id == product_id)).mappings().first()
    if row is None:
        raise ApiError(404, "product-not-found", f'No product with id "{product_id}".')
    product = _with_offers(conn, [row])[0]
    if profile_id is not None:
        response.headers["Cache-Control"] = PRIVATE
        profile = rec_profile(conn, profile_id)
        if profile is not None and profile.has_preferences:
            rules = broken_rules(row, profile, _names(conn))
            eligible = conn.execute(
                select(engine.eligible(profile)).select_from(engine.JOINED).where(t.product.c.id == product_id)
            ).scalar_one()
            product.fit = s.Fit(
                eligible=bool(eligible),
                broken_rules=[s.BrokenRule.model_validate(r, from_attributes=True) for r in rules],
            )
    return product


@router.get(
    "/products/{product_id}/alternatives",
    response_model=s.Alternatives,
    summary="Better choices in the same category for your profile",
)
def get_alternatives(conn: Conn, product_id: str, profile_id: OptionalProfileId, response: Response) -> s.Alternatives:
    profile = _require_preferences(conn, profile_id)
    response.headers["Cache-Control"] = PRIVATE
    eligible, score = engine.eligible(profile), engine.score(profile)
    viewed = (
        conn.execute(
            select(t.product, *_FEATURES, score.label("score"), eligible.label("eligible"))
            .select_from(engine.JOINED)
            .where(t.product.c.id == product_id)
        )
        .mappings()
        .first()
    )
    if viewed is None:
        raise ApiError(404, "product-not-found", f'No product with id "{product_id}".')
    p = t.product.c
    where = [eligible, p.id != product_id, p.category.is_not_distinct_from(viewed["category"])]
    if viewed["eligible"]:
        where.append(score > viewed["score"])
    rows = (
        conn.execute(
            select(t.product, *_FEATURES, score.label("score"))
            .select_from(engine.JOINED)
            .where(*where)
            .order_by(*engine.order_by(score))
            .limit(weights.MAX_ALTERNATIVES)
        )
        .mappings()
        .all()
    )
    names = _names(conn)
    items = _with_offers(conn, rows)
    for item, row in zip(items, rows, strict=True):
        item.recommendation = s.Recommendation(
            score=row["score"], reasons=_reasons(comparison(row, viewed, profile, names))
        )
    return s.Alternatives(
        items=items,
        viewed_eligible=bool(viewed["eligible"]),
        viewed_score=viewed["score"] if viewed["eligible"] else None,
    )


@router.get("/vocabulary", response_model=s.VocabularyResponse, summary="Ingredients, groups and term counts")
def get_vocabulary(conn: Conn, request: Request, response: Response) -> Any:
    load_id = conn.execute(
        select(func.max(t.catalog_load.c.id)).where(t.catalog_load.c.status == "succeeded")
    ).scalar_one()
    etag = f'W/"catalog-{load_id or 0}"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag})
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "no-cache"

    members: dict[str, list[str]] = defaultdict(list)
    for g, m in conn.execute(
        select(t.group_member.c.group_id, t.group_member.c.ingredient_id).order_by(
            t.group_member.c.group_id, t.group_member.c.position
        )
    ):
        members[g].append(m)
    ingredients, groups = [], []
    for term in conn.execute(select(t.term).order_by(t.term.c.position)).mappings():
        if term["kind"] == "ingredient":
            ingredients.append(s.VocabularyIngredient(id=term["id"], name=term["name"], synonyms=term["synonyms"]))
        else:
            groups.append(
                s.VocabularyGroup(
                    id=term["id"],
                    name=term["name"],
                    synonyms=term["synonyms"],
                    members=members[term["id"]],
                    rationale=term["rationale"],
                )
            )
    counts = {term_id: n for term_id, n in conn.execute(select(t.term_count.c.term_id, t.term_count.c.products))}
    return s.VocabularyResponse(ingredients=ingredients, groups=groups, counts=counts)


def _with_offers(conn: Connection, rows: list[RowMapping] | Any) -> list[s.Product]:
    ids = [r["id"] for r in rows]
    offers: dict[str, list[s.Offer]] = defaultdict(list)
    if ids:
        for o in conn.execute(
            select(t.offer).where(t.offer.c.product_id.in_(ids)).order_by(t.offer.c.product_id, t.offer.c.position)
        ).mappings():
            offers[o["product_id"]].append(
                s.Offer(
                    source=o["source"],
                    price_inr=o["price_inr"],
                    mrp_inr=o["mrp_inr"],
                    url=o["url"],
                    available=o["available"],
                    updated_at=o["updated_at"],
                )
            )
    return [_product(r, offers[r["id"]]) for r in rows]


def _product(r: RowMapping, offers: list[s.Offer]) -> s.Product:
    provenance = (
        s.Provenance(source=r["provenance_source"], url=r["provenance_url"], fetched_at=r["fetched_at"] or "")
        if r["provenance_source"] and r["provenance_url"]
        else None
    )
    quantity = (
        s.NetQuantity(value=r["net_qty_value"], unit=r["net_qty_unit"])
        if r["net_qty_value"] is not None and r["net_qty_unit"] is not None
        else None
    )
    return s.Product(
        id=r["id"],
        name=r["name"],
        brand=r["brand"] or UNKNOWN_BRAND,
        category=r["category"] or OTHER_CATEGORY,
        net_quantity=quantity,
        gtin=r["gtin"],
        provenance=provenance,
        ingredients=[s.IngredientEntry.model_validate(e) for e in r["ingredients"]],
        nutrition=s.Nutrition(
            basis=r["nutrition_basis"],
            energy_kcal=r["energy_kcal"],
            protein_g=r["protein_g"],
            carbs_g=r["carbs_g"],
            total_sugars_g=r["total_sugars_g"],
            fat_g=r["fat_g"],
            sat_fat_g=r["sat_fat_g"],
            sodium_mg=r["sodium_mg"],
            added_sugars_g=r["added_sugars_g"],
            trans_fat_g=r["trans_fat_g"],
            fibre_g=r["fibre_g"],
            cholesterol_mg=r["cholesterol_mg"],
        ),
        offers=offers,
        notes=r["notes"],
        composition=list(r["composition"]),
        label_status=r["label_status"],
        nutrition_complete=r["nutrition_complete"],
        allergens=list(r["allergens"]),
        traces=list(r["traces"]),
        diets=s.Diets(
            vegetarian=r["diet_vegetarian"], eggetarian=r["diet_eggetarian"], vegan=r["diet_vegan"], jain=r["diet_jain"]
        ),
        nova_group=r["nova_group"],
    )
