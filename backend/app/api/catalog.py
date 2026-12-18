"""Read-only catalog routes: filtered search, product detail, vocabulary."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from functools import cache
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query, Request, Response
from sqlalchemy import ColumnElement, Connection, RowMapping, and_, func, or_, select

from app.api import schemas as s
from app.api.deps import Conn
from app.api.errors import ApiError
from app.api.profiles import OptionalProfileId, rec_profile
from app.db import tables as t
from app.domain.match import NUTRIENT_BOUNDS
from app.domain.shelves import Shelf, load_shelves
from app.recommend import engine, weights
from app.recommend.profile import GOAL_COLUMNS, RecProfile
from app.recommend.reasons import broken_rules, comparison, reasons

router = APIRouter()

DEFAULT_LIMIT = 50
MAX_LIMIT = 100
UNKNOWN_BRAND = "Unknown brand"
OTHER_CATEGORY = "Other"
NON_FOOD_CATEGORY = "Non-food"
"""Cosmetics, household goods and the like (app.ingest.categories.NON_FOOD): never listed by a search."""


def _split(value: str | None) -> list[str]:
    if not value:
        return []
    seen: dict[str, None] = {}
    for part in value.split(","):
        part = part.strip()
        if part:
            seen[part] = None
    return list(seen)


@cache
def shelves() -> list[Shelf]:
    return load_shelves()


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
    shelf: Annotated[
        str | None, Query(description="A shelf id (GET /shelves); unknown ids are ignored and reported")
    ] = None,
    protein_min: Annotated[float | None, Query(ge=0, description="Protein at least this, g per 100 g/ml")] = None,
    fibre_min: Annotated[float | None, Query(ge=0, description="Fibre at least this, g per 100 g/ml")] = None,
    sugar_max: Annotated[float | None, Query(ge=0, description="Total sugars at most this, g per 100 g/ml")] = None,
    added_sugar_max: Annotated[
        float | None, Query(ge=0, description="Added sugars at most this, g per 100 g/ml")
    ] = None,
    sodium_max: Annotated[float | None, Query(ge=0, description="Sodium at most this, mg per 100 g/ml")] = None,
    satfat_max: Annotated[float | None, Query(ge=0, description="Saturated fat at most this, g per 100 g/ml")] = None,
    profile_id: OptionalProfileId = None,
) -> s.ProductPage:
    limit = min(limit, MAX_LIMIT)
    inc, exc = _split(include), _split(exclude)
    known = _known_terms(conn, inc + exc)
    ignored = [x for x in inc + exc if x not in known]
    ignored_shelf = shelf if shelf and shelf not in {x.id for x in shelves()} else None
    bounds = {
        name: value
        for name, value in (
            ("protein_min", protein_min),
            ("fibre_min", fibre_min),
            ("sugar_max", sugar_max),
            ("added_sugar_max", added_sugar_max),
            ("sodium_max", sodium_max),
            ("satfat_max", satfat_max),
        )
        if value is not None
    }
    f = Filters(
        include=[x for x in inc if x in known],
        exclude=[x for x in exc if x in known],
        complete_only=complete,
        shelf=shelf if shelf and not ignored_shelf else None,
        nutrients=bounds,
    )
    profile = None
    if order == "recommended":
        profile = _require_preferences(conn, profile_id)
        response.headers["Cache-Control"] = PRIVATE
    page = search(conn, f, limit, offset, profile)
    page.ignored_terms = ignored
    page.ignored_shelf = ignored_shelf
    return page


def search(conn: Connection, f: Filters, limit: int, offset: int, profile: RecProfile | None) -> s.ProductPage:
    """One page of products matching the filters: by name, or in recommended order for the profile. Serves
    GET /products and the Ask page alike."""
    page = s.ProductPage(items=[], total=0, limit=limit, offset=offset, next_offset=None, ignored_terms=[])
    if profile is not None:
        return _recommended(conn, profile, f, page)

    where = filter_clause(f)
    if f.nutrients:
        page.left_out_nutrition = conn.execute(
            select(func.count()).select_from(t.product).where(*missing_nutrition_clause(f))
        ).scalar_one()
    total = conn.execute(select(func.count()).select_from(t.product).where(*where)).scalar_one()
    rows = (
        conn.execute(
            select(t.product).where(*where).order_by(t.product.c.name, t.product.c.id).limit(limit).offset(offset)
        )
        .mappings()
        .all()
    )
    page.items = _with_offers(conn, rows)
    page.total = total
    page.next_offset = offset + limit if offset + limit < total else None
    return page


@dataclass
class Filters:
    """Everything a product search filters on (catalog-api, "Shelf and nutrient filters in search")."""

    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    complete_only: bool = False
    shelf: str | None = None
    nutrients: dict[str, float] = field(default_factory=dict)
    """NUTRIENT_BOUNDS parameter name → bound."""


# NUTRIENT_BOUNDS nutrition keys → product columns.
_NUTRIENT_COLUMNS = {
    "proteinG": t.product.c.protein_g,
    "fibreG": t.product.c.fibre_g,
    "totalSugarsG": t.product.c.total_sugars_g,
    "addedSugarsG": t.product.c.added_sugars_g,
    "sodiumMg": t.product.c.sodium_mg,
    "satFatG": t.product.c.sat_fat_g,
}


def _bounded(f: Filters) -> list[tuple[Any, ColumnElement[bool]]]:
    """(column, the bound as a condition) for each nutrient bound."""
    out: list[tuple[Any, ColumnElement[bool]]] = []
    for param, bound in f.nutrients.items():
        key, kind = NUTRIENT_BOUNDS[param]
        column = _NUTRIENT_COLUMNS[key]
        out.append((column, column >= bound if kind == "min" else column <= bound))
    return out


def _base_clause(f: Filters) -> list[ColumnElement[bool]]:
    """ingredient-search, "Include and exclude filtering": containment is judged on recognised ingredients
    only; a missing label never passes a filter; an excluded name in unrecognised text fails the product."""
    p = t.product.c
    where: list[ColumnElement[bool]] = [p.category.is_distinct_from(NON_FOOD_CATEGORY)]
    if f.include or f.exclude:
        where.append(p.label_status != "missing")
    if f.include:
        where.append(p.composition.contains(f.include))
    if f.exclude:
        where.append(~or_(p.composition.overlap(f.exclude), p.text_hits.overlap(f.exclude)))
    if f.complete_only:
        where.append(p.label_status == "complete")
    if f.shelf:
        where.append(p.shelves.contains([f.shelf]))
    return where


def filter_clause(f: Filters) -> list[ColumnElement[bool]]:
    """The search filter. A nutrient bound needs the nutrient stated: NULL never passes (mirrors
    app.domain.match.passes_nutrients)."""
    return [*_base_clause(f), *(and_(column.is_not(None), cond) for column, cond in _bounded(f))]


def missing_nutrition_clause(f: Filters) -> list[ColumnElement[bool]]:
    """Products left out only because a bounded nutrient is not stated (mirrors left_out_for_nutrition)."""
    bounded = _bounded(f)
    return [
        *_base_clause(f),
        *(or_(column.is_(None), cond) for column, cond in bounded),
        or_(*(column.is_(None) for column, _ in bounded)),
    ]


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


def _recommended(conn: Connection, profile: RecProfile, f: Filters, page: s.ProductPage) -> s.ProductPage:
    """recommendations, "Recommended order within a search": eligible products only, by score; the products that
    match the search but break a hard rule are counted as left out. Products left out for missing nutrition are
    counted among eligible ones, so no product is counted twice."""
    limit, offset = page.limit, page.offset
    where = filter_clause(f)
    eligible, score = engine.eligible(profile), engine.score(profile)
    matches, total = conn.execute(
        select(func.count(), func.count().filter(eligible)).select_from(engine.JOINED).where(*where)
    ).one()
    if f.nutrients:
        page.left_out_nutrition = conn.execute(
            select(func.count()).select_from(engine.JOINED).where(*missing_nutrition_clause(f), eligible)
        ).scalar_one()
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
    page.items = items
    page.total = total
    page.next_offset = offset + limit if offset + limit < total else None
    page.left_out = matches - total
    return page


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


def _current_load(conn: Connection) -> int:
    return (
        conn.execute(select(func.max(t.catalog_load.c.id)).where(t.catalog_load.c.status == "succeeded")).scalar_one()
        or 0
    )


def _not_modified(request: Request, response: Response, load_id: int) -> Response | None:
    """A weak ETag per catalog load: the answer only changes when the catalog is reloaded."""
    etag = f'W/"catalog-{load_id}"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag})
    response.headers["ETag"] = etag
    response.headers["Cache-Control"] = "no-cache"
    return None


_shelf_counts: dict[int, dict[str, tuple[int, int]]] = {}


@router.get("/shelves", response_model=s.ShelvesResponse, summary="Shop-by shelves with product counts")
def get_shelves(conn: Conn, request: Request, response: Response) -> Any:
    load_id = _current_load(conn)
    if (cached := _not_modified(request, response, load_id)) is not None:
        return cached
    if load_id not in _shelf_counts:
        shelf = func.unnest(t.product.c.shelves).label("shelf")
        # Counted as a search would list them: never Non-food.
        inner = (
            select(shelf, t.product.c.label_status)
            .where(t.product.c.category.is_distinct_from(NON_FOOD_CATEGORY))
            .subquery()
        )
        counts = conn.execute(
            select(inner.c.shelf, func.count(), func.count().filter(inner.c.label_status == "complete")).group_by(
                inner.c.shelf
            )
        ).all()
        _shelf_counts.clear()
        _shelf_counts[load_id] = {row[0]: (row[1], row[2]) for row in counts}
    counts = _shelf_counts[load_id]
    return s.ShelvesResponse(
        shelves=[
            s.ShelfInfo(
                id=x.id, name=x.label, products=counts.get(x.id, (0, 0))[0], complete=counts.get(x.id, (0, 0))[1]
            )
            for x in shelves()
        ]
    )


@router.get("/vocabulary", response_model=s.VocabularyResponse, summary="Ingredients, groups and term counts")
def get_vocabulary(conn: Conn, request: Request, response: Response) -> Any:
    if (cached := _not_modified(request, response, _current_load(conn))) is not None:
        return cached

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
            ingredients.append(
                s.VocabularyIngredient(
                    id=term["id"], name=term["name"], synonyms=term["synonyms"], counts_as=term["counts_as"]
                )
            )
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
        shelves=list(r["shelves"]),
        diet_marks=list(r["diet_marks"]),
    )
