"""Read-only catalog routes: filtered search, product detail, vocabulary."""

from __future__ import annotations

from collections import defaultdict
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request, Response
from sqlalchemy import Connection, RowMapping, func, select

from app.api import schemas as s
from app.api.deps import Conn
from app.api.errors import ApiError
from app.db import tables as t

router = APIRouter()

DEFAULT_LIMIT = 50
MAX_LIMIT = 100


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
    include: Annotated[
        str | None, Query(alias="in", description="Comma-separated term ids; all must be contained")
    ] = None,
    exclude: Annotated[
        str | None, Query(alias="ex", description="Comma-separated term ids; none may be contained")
    ] = None,
    limit: Annotated[int, Query(ge=1, description=f"Page size; at most {MAX_LIMIT}")] = DEFAULT_LIMIT,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> s.ProductPage:
    limit = min(limit, MAX_LIMIT)
    inc, exc = _split(include), _split(exclude)
    known = _known_terms(conn, inc + exc)
    ignored = [x for x in inc + exc if x not in known]
    inc = [x for x in inc if x in known]
    exc = [x for x in exc if x in known]

    where = []
    if inc:
        where.append(t.product.c.composition.contains(inc))
    if exc:
        where.append(~t.product.c.composition.overlap(exc))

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


@router.get("/products/{product_id}", response_model=s.Product, summary="One product with all its fields")
def get_product(conn: Conn, product_id: str) -> s.Product:
    row = conn.execute(select(t.product).where(t.product.c.id == product_id)).mappings().first()
    if row is None:
        raise ApiError(404, "product-not-found", f'No product with id "{product_id}".')
    return _with_offers(conn, [row])[0]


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
    return s.Product(
        id=r["id"],
        name=r["name"],
        brand=r["brand"],
        category=r["category"],
        net_quantity=s.NetQuantity(value=r["net_qty_value"], unit=r["net_qty_unit"]),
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
    )
