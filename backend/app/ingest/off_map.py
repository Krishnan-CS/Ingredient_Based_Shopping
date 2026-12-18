"""Map one Open Food Facts record to our product fields (catalog-ingestion, "Field mapping").

Two input shapes are accepted and turned into one `OffRecord` first:
- a row of the bulk Parquet export (`record_from_row`), used for the India catalog;
- a product from the OFF JSON API (`record_from_api`), used by the saved sample snapshots.

Name, brand, quantity and nutrition follow the same rules as `scripts/off-map.ts`; both are tested against
`shared/test-vectors/off-map/`. Ingredients come from OFF's parsed ingredient tree, which carries taxonomy
ids; the TypeScript importer parses label text instead because the API records it reads have no tree.
Nothing here touches the network, the database or the vocabulary.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from app.domain.normalize import normalize_label_text
from app.ingest.categories import NON_FOOD, OTHER, CategoryRule, looks_like_cosmetic, map_category

OFF_PRODUCT_URL = "https://world.openfoodfacts.org/product/{code}"
DRINK_CATEGORY = "Beverages"

Basis = Literal["100g", "100ml"]


@dataclass
class OffEntry:
    """One entry of OFF's parsed ingredient list."""

    text: str
    off_id: str | None = None
    contains: list[OffEntry] = field(default_factory=list)
    explicit_id: str | None = None
    """A term id set by a curated override; it wins over every other way of resolving the entry."""
    processing: str | None = None
    """OFF's processing tags, which its parser took out of the text ("Curry Leaves" → "Curry" + "en:leaf")."""


@dataclass
class OffRecord:
    """The fields we read from OFF, whatever shape they came in."""

    code: str
    lang: str | None
    names: dict[str, str]
    """Language code (or "main") → product name."""
    texts: dict[str, str]
    """Language code (or "main") → ingredient text."""
    brands: str | None = None
    quantity: str | None = None
    product_quantity: str | float | None = None
    product_quantity_unit: str | None = None
    tree: list[dict[str, Any]] | None = None
    nutriments: dict[str, float] = field(default_factory=dict)
    """`<nutrient>_100g` → value, as in the API (sodium in g)."""
    nutrition_data_per: str | None = None
    allergens: list[str] = field(default_factory=list)
    traces: list[str] = field(default_factory=list)
    analysis: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)
    """OFF label tags; only the diet marks among them are used (see DIET_MARKS)."""
    categories: list[str] = field(default_factory=list)
    nova_group: int | None = None
    popularity: int | None = None
    generic_names: dict[str, str] = field(default_factory=dict)
    """Language code (or "main") → generic name ("Roasted Bengal gram"): the name when the product has none."""


@dataclass
class MappedProduct:
    id: str
    gtin: str
    name: str
    brand: str | None
    category: str
    net_quantity: tuple[float, str] | None
    nutrition: dict[str, Any]
    """`basis` plus every nutrient key; unknown nutrients are None, never 0."""
    entries: list[OffEntry] | None
    """None when the product has no ingredient list."""
    ingredients_text: str | None
    allergens: list[str]
    traces: list[str]
    analysis: list[str]
    diet_marks: list[str]
    """Diet marks on the pack, from DIET_MARKS: "vegetarian", "non-vegetarian", "vegan"."""
    off_categories: list[str]
    nova_group: int | None
    popularity: int | None
    url: str
    fetched_at: str
    notes: str | None = None
    dropped_fragments: int = 0
    """Parser fragments left out of `entries` (see is_fragment)."""


@dataclass
class Skipped:
    code: str
    reason: str


# ---------------------------------------------------------------------------
# Input shapes


def _lang_texts(items: Iterable[Mapping[str, Any]] | None) -> dict[str, str]:
    return {str(i["lang"]): str(i["text"]) for i in items or () if i.get("text")}


def _int(value: Any) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number


def record_from_row(row: Mapping[str, Any]) -> OffRecord:
    """A row of OFF's Parquet export (as read by DuckDB: lists of structs become lists of dicts)."""
    tree = json.loads(row["ingredients"]) if row.get("ingredients") else None
    nutriments: dict[str, float] = {}
    for n in row.get("nutriments") or ():
        value = n.get("100g")
        if n.get("name") and value is not None:
            nutriments[f"{n['name']}_100g"] = float(value)
    nova = _int(row.get("nova_group"))
    return OffRecord(
        code=str(row["code"]),
        lang=row.get("lang"),
        names=_lang_texts(row.get("product_name")),
        texts=_lang_texts(row.get("ingredients_text")),
        brands=row.get("brands"),
        quantity=row.get("quantity"),
        product_quantity=row.get("product_quantity"),
        product_quantity_unit=row.get("product_quantity_unit"),
        tree=tree if isinstance(tree, list) else None,
        nutriments=nutriments,
        nutrition_data_per=row.get("nutrition_data_per"),
        allergens=list(row.get("allergens_tags") or ()),
        traces=list(row.get("traces_tags") or ()),
        analysis=list(row.get("ingredients_analysis_tags") or ()),
        labels=list(row.get("labels_tags") or ()),
        categories=list(row.get("categories_tags") or ()),
        nova_group=nova if nova in (1, 2, 3, 4) else None,
        popularity=_int(row.get("unique_scans_n")),
        generic_names=_lang_texts(row.get("generic_name")),
    )


def _suffixed(product: Mapping[str, Any], prefix: str) -> dict[str, str]:
    out: dict[str, str] = {}
    if product.get(prefix):
        out["main"] = str(product[prefix])
    for key, value in product.items():
        if key.startswith(prefix + "_") and value and len(key) - len(prefix) - 1 in (2, 3):
            out[key[len(prefix) + 1 :]] = str(value)
    return out


def record_from_api(product: Mapping[str, Any]) -> OffRecord:
    """A product object from OFF's JSON API (`/api/v2/product/<code>.json`)."""
    nutriments: dict[str, float] = {}
    for key, value in (product.get("nutriments") or {}).items():
        if key.endswith("_100g"):
            try:
                nutriments[key] = float(value)
            except (TypeError, ValueError):
                continue
    nova = _int(product.get("nova_group"))
    tree = product.get("ingredients")
    return OffRecord(
        code=str(product["code"]),
        lang=product.get("lang"),
        names=_suffixed(product, "product_name"),
        texts=_suffixed(product, "ingredients_text"),
        brands=product.get("brands"),
        quantity=product.get("quantity"),
        product_quantity=product.get("product_quantity"),
        product_quantity_unit=product.get("product_quantity_unit"),
        tree=tree if isinstance(tree, list) else None,
        nutriments=nutriments,
        nutrition_data_per=product.get("nutrition_data_per"),
        allergens=list(product.get("allergens_tags") or ()),
        traces=list(product.get("traces_tags") or ()),
        analysis=list(product.get("ingredients_analysis_tags") or ()),
        labels=list(product.get("labels_tags") or ()),
        categories=list(product.get("categories_tags") or ()),
        nova_group=nova if nova in (1, 2, 3, 4) else None,
        popularity=_int(product.get("unique_scans_n")),
        generic_names=_suffixed(product, "generic_name"),
    )


# ---------------------------------------------------------------------------
# Text (same rules as cleanText in scripts/off-map.ts)

_ENTITIES = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'", "&apos;": "'"}
_ENTITY = re.compile(r"&(?:amp|lt|gt|quot|apos|#39);")
_OCR_I = re.compile(r"\b(?:[lt1]|10)?[o0](di[sz]ed)\b", re.IGNORECASE)
_MARKERS = re.compile(r"[*~+†#]+")
_LEADING_LABEL = re.compile(r"^\s*ingredients?\s*[:-]\s*", re.IGNORECASE)


def clean_text(s: str) -> str:
    s = _ENTITY.sub(lambda m: _ENTITIES[m.group(0)], s)
    s = _OCR_I.sub(lambda m: "Io" + m.group(1).lower(), s)
    s = _MARKERS.sub("", s)
    s = _LEADING_LABEL.sub("", s)
    return re.sub(r"\s+", " ", s).strip()


def pick_language(values: Mapping[str, str], lang: str | None) -> tuple[str, str] | None:
    """English first, then the product's main language. Returns (language, text)."""
    for key in ("en", "main", lang):
        if key and values.get(key, "").strip():
            return key if key != "main" else (lang or "main"), values[key]
    return None


# ---------------------------------------------------------------------------
# Quantity and nutrition (same rules as parseQuantity/mapNutrition in scripts/off-map.ts)

_UNITS: dict[str, tuple[str, float]] = {
    "g": ("g", 1),
    "gm": ("g", 1),
    "gms": ("g", 1),
    "gram": ("g", 1),
    "grams": ("g", 1),
    "kg": ("g", 1000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "ltr": ("ml", 1000),
    "litre": ("ml", 1000),
    "liter": ("ml", 1000),
}
_QUANTITY = re.compile(r"(\d+(?:[.,]\d+)?)\s*(kg|gms?|grams?|g|ml|ltr|litre|liter|l)\b", re.IGNORECASE)


def js_round(x: float, places: int = 2) -> float:
    """Math.round semantics (half up), so Python and TypeScript agree on every value."""
    factor = 10**places
    return math.floor(x * factor + 0.5) / factor


def parse_quantity(r: OffRecord) -> tuple[float, str] | None:
    m = _QUANTITY.search(r.quantity or "")
    if m:
        unit, factor = _UNITS[m.group(2).lower()]
        return js_round(float(m.group(1).replace(",", ".")) * factor), unit
    try:
        value = float(r.product_quantity) if r.product_quantity is not None else 0
    except ValueError:
        value = 0
    unit_factor = _UNITS.get((r.product_quantity_unit or "").lower())
    if value > 0 and math.isfinite(value) and unit_factor:
        return value * unit_factor[1], unit_factor[0]
    return None


CORE_NUTRIENTS = ("energyKcal", "proteinG", "carbsG", "totalSugarsG", "fatG", "satFatG", "sodiumMg")
OPTIONAL_NUTRIENTS = ("addedSugarsG", "transFatG", "fibreG", "cholesterolMg")


def _num(n: Mapping[str, float], key: str) -> float | None:
    value = n.get(key)
    return value if value is not None and math.isfinite(value) and value >= 0 else None


def map_nutrition(r: OffRecord, basis: Basis) -> dict[str, Any]:
    n = r.nutriments
    kj = _num(n, "energy-kj_100g")
    if kj is None:
        kj = _num(n, "energy_100g")
    kcal = _num(n, "energy-kcal_100g")
    if kcal is None and kj is not None:
        kcal = kj / 4.184
    sodium_g = _num(n, "sodium_100g")
    salt = _num(n, "salt_100g")
    if sodium_g is None and salt is not None:
        sodium_g = salt / 2.5
    cholesterol_g = _num(n, "cholesterol_100g")

    def r2(x: float | None, places: int = 2) -> float | None:
        return None if x is None else js_round(x, places)

    return {
        "basis": basis,
        "energyKcal": r2(kcal, 0),
        "proteinG": r2(_num(n, "proteins_100g")),
        "carbsG": r2(_num(n, "carbohydrates_100g")),
        "totalSugarsG": r2(_num(n, "sugars_100g")),
        "fatG": r2(_num(n, "fat_100g")),
        "satFatG": r2(_num(n, "saturated-fat_100g")),
        # OFF stores sodium in grams; we store mg.
        "sodiumMg": r2(None if sodium_g is None else sodium_g * 1000, 0),
        "addedSugarsG": r2(_num(n, "added-sugars_100g")),
        "transFatG": r2(_num(n, "trans-fat_100g")),
        "fibreG": r2(_num(n, "fiber_100g")),
        "cholesterolMg": r2(None if cholesterol_g is None else cholesterol_g * 1000),
    }


def nutrition_complete(nutrition: Mapping[str, Any]) -> bool:
    return all(nutrition.get(k) is not None for k in CORE_NUTRIENTS)


# ---------------------------------------------------------------------------
# Ingredients


# Pieces OFF's parser splits off that are not ingredients: roman-numeral suffixes of additive codes ("500(ii)"),
# one- and two-digit numbers, one- and two-letter scraps (Ayurvedic part abbreviations such as "Rt" for root), and
# section headers, a bare "and" left from "(508, 412 and 415)", and "Eii" left from "E340 (ii)". Three- and four-digit
# additive codes are kept: they are ingredients, if unrecognised ones. What OFF parsed beneath a fragment is kept.
_FRAGMENT = re.compile(r"[^\w]*|[ivx]+|e[ivx]{1,4}|\d{1,2}|[a-z]{1,2}|and")
_HEADERS = frozenset(
    {
        "ingredients", "ingredient", "contains", "outer layer", "inner layer", "centre filling", "filling",
        "spice content", "salt content", "proprietary food",
    }
)  # fmt: skip
# Text that is not an ingredient list at all, dropped with everything beneath it: advisories ("may contain" lists
# traces, which come from OFF's trace tags and must never join the composition), nutrition-table rows, and
# packaging text.
_NOT_INGREDIENTS = frozenset(
    {
        "may contain", "may", "allergen information", "allergen advice",
        "energy", "total fat", "saturated fat", "trans fat", "carbohydrate", "carbohydrates", "total sugars",
        "added sugar", "added sugars", "cholesterol", "kcal", "rda", "serving size", "per serve", "per", "each",
        "mrp", "incl", "of all taxes", "approx", "ltd", "lic", "mfd", "mfg", "mktd", "batch no", "use by",
        "net weight", "plot no", "store in a cool", "india", "mumbai", "maharashtra", "usp", "q s", "min",
        "marketed by", "match the symbol",
    }
)  # fmt: skip
# "Numbers in brackets are as per International Numbering System", in its many wordings and spellings.
# Only when the note is the entry's whole text: joined to an ingredient, it must not take the ingredient with it.
_INS_NOTE = re.compile(
    r"(?:\w{1,4} |(?:the )?numbers? (?:\w+ ){0,5})?(?:as per (?:the )?)?\w*ational numbering system(?: ins)?"
)


def is_fragment(text: str) -> bool:
    """A parser fragment or section header: dropped, keeping what OFF parsed beneath it."""
    t = normalize_label_text(text)
    return _FRAGMENT.fullmatch(t) is not None or t in _HEADERS


def is_not_ingredient(text: str) -> bool:
    """Advisory, nutrition or packaging text: dropped together with what OFF parsed beneath it."""
    t = normalize_label_text(text)
    return t in _NOT_INGREDIENTS or _INS_NOTE.fullmatch(t) is not None


_OPEN, _CLOSE = "([{", ")]}"
# Advisory wording: a list that contains it is never split, so "may contain wheat, barley" cannot turn the
# barley into an ingredient.
ADVISORY = re.compile(r"\b(?:may contain|contains?|allergens?|traces?)\b")


def split_top_level_commas(text: str) -> list[str]:
    """Split at commas outside brackets: "Rolled Oats, Rice Flakes (Jowar, Ragi)" → two parts."""
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for ch in text:
        if ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    parts.append("".join(current))
    return [p.strip() for p in parts if p.strip()]


def _unsplit_list(text: str, contains: list[OffEntry]) -> list[str] | None:
    """The parts of a list OFF's parser left as one ingredient ("Rolled Oats, Rice Flakes, Quinoa Flakes" or
    "412,466"), or None when the entry is not one. Only a leaf is split: OFF parsed what has sub-ingredients."""
    if contains or "," not in text or ADVISORY.search(normalize_label_text(text)):
        return None
    parts = split_top_level_commas(text)
    return parts if len(parts) > 1 else None


# Trace and facility advisories. OFF splits "May Contain Tree Nuts, Wheat, Barley and Soy" into an entry for the
# advisory and top-level siblings for the rest of its list.
_TRACE_ADVISORY = re.compile(
    r"\b(?:may contain|traces? of|may be present"
    r"|(?:manufactured|processed|made|produced|packed) (?:in|on) a (?:facility|plant|line|unit))\b"
)
_ALLERGEN_NAMES = frozenset(
    {
        "milk", "milk solids", "milk products", "wheat", "soy", "soya", "soybean", "soybeans", "soyabean",
        "soy products", "soya products", "nuts", "tree nuts", "tree nut", "nut", "peanuts", "peanut",
        "groundnuts", "groundnut", "sesame", "sesame seeds", "mustard", "gluten", "cereals containing gluten",
        "barley", "oats", "rye", "egg", "eggs", "fish", "crustaceans", "crustacean", "shellfish", "molluscs",
        "mollusc", "almonds", "almond", "cashews", "cashew", "cashewnuts", "cashew nuts", "pistachios",
        "pistachio", "walnuts", "walnut", "hazelnuts", "hazelnut", "pecans", "pecan", "oat", "sesame seed",
        "mustard seeds", "mustard seed", "celery", "lupin", "lupine", "sulphites", "sulphite", "sulfites", "sulfite",
    }
)  # fmt: skip
_JOIN = re.compile(r"(?:^|\s+)(?:and|et|or)\s+|\s*&\s*|\s*,\s*")


_ALLERGEN_HEADING = re.compile(r"\ballerg(?:en|ens|y)\b")


def _mentions_trace_advisory(node: Mapping[str, Any]) -> bool:
    """The node's own text is a trace or facility advisory, or it is an allergen heading ("Allergen Information")
    with one beneath it. An advisory inside an ingredient's own list ("Choco Chips (Sugar, may contain nuts)")
    does not count: what follows that ingredient is not part of the advisory."""
    text = normalize_label_text(str(node.get("text") or ""))
    if _TRACE_ADVISORY.search(text):
        return True
    heading = _ALLERGEN_HEADING.search(text) is not None
    return heading and any(_advisory_beneath(c) for c in node.get("ingredients") or ())


def _advisory_beneath(node: Mapping[str, Any]) -> bool:
    if _TRACE_ADVISORY.search(normalize_label_text(str(node.get("text") or ""))):
        return True
    return any(_advisory_beneath(c) for c in node.get("ingredients") or ())


def _is_allergen_list(text: str) -> bool:
    """Only allergen names: "Wheat", "Barley and Soy", "BARLEY et NUTS", "and wheat"."""
    parts = [p for p in _JOIN.split(text.lower().strip()) if p]
    return bool(parts) and all(normalize_label_text(p) in _ALLERGEN_NAMES for p in parts)


# A connector OFF left at the start of an entry: "and 412", "& 471" from "Thickeners (508, 412 and 415)".
_LEADING_CONNECTOR = re.compile(r"^\s*(?:and\s+|&\s*)", re.IGNORECASE)
# OFF writes a comma between digits as U+201A so decimals do not split: "442<U+201A>476" stays one entry.
_LOW_COMMA = "\u201a"
_CODE_PART = re.compile(r"(?:(?:e|ins)\s*)?\d{3,4}\s*[a-z]?(?:\s*\(?[ivx]+\)?)?", re.IGNORECASE)
# Words that qualify a flavouring or colour but name no substance: OFF splits "Natural and Nature Identical
# Flavouring Substances" at "and", and "Flavouring Substances" into two entries.
_QUALIFIERS = frozenset({"natural", "artificial", "nature", "substances", "substance", "identical"})
_FLAVOUR_WORD = re.compile(r"flavou?r|colou?r|identical")


def _code_list(text: str) -> str:
    """ "442<U+201A>476" → "442,476" when every part is an additive code, so it is split like any comma list."""
    if _LOW_COMMA in text and all(_CODE_PART.fullmatch(p.strip()) for p in text.split(_LOW_COMMA)):
        return text.replace(_LOW_COMMA, ",")
    return text


def _drop_qualifiers(out: list[OffEntry], dropped: list[str]) -> list[OffEntry]:
    """Drop a qualifier leaf ("Natural", "Substances") next to a flavouring or colour entry."""
    kept: list[OffEntry] = []
    for i, e in enumerate(out):
        neighbours = out[max(0, i - 1) : i] + out[i + 1 : i + 2]
        if (
            not e.contains
            and normalize_label_text(e.text) in _QUALIFIERS
            and any(_FLAVOUR_WORD.search(normalize_label_text(n.text)) for n in neighbours)
        ):
            dropped.append(e.text)
        else:
            kept.append(e)
    return kept


def _entries(tree: Sequence[Mapping[str, Any]], dropped: list[str]) -> list[OffEntry]:
    out: list[OffEntry] = []
    after_advisory = False
    for node in tree:
        # Label text is kept as printed (no re-casing: "INS 471" must not become "Ins 471").
        text = _code_list(_LEADING_CONNECTOR.sub("", clean_text(str(node.get("text") or ""))))
        # The allergen names that follow a trace advisory are the rest of its list, not ingredients: traces
        # come from OFF's trace tags and must never join the composition.
        if after_advisory and text and _is_allergen_list(text):
            dropped.append(text)
            continue
        after_advisory = _mentions_trace_advisory(node)
        if text and is_not_ingredient(text):
            dropped.append(text)
            continue
        off_id = node.get("id") or None
        contains = _entries(node.get("ingredients") or (), dropped)
        if not text and not off_id and not contains:
            continue
        if is_fragment(text):
            # Not an ingredient: drop it, keeping anything OFF parsed beneath it.
            dropped.append(text)
            out.extend(contains)
            continue
        parts = _unsplit_list(text, contains)
        if parts is not None:
            # OFF's id for such an entry is the whole list ("en:rolled-oats-rice-flakes-quinoa-flakes"), so the
            # parts carry none: each is resolved by its own text.
            out.extend(_entries([{"text": p} for p in parts], dropped))
            continue
        processing = node.get("processing") or None
        out.append(OffEntry(text=text or str(off_id), off_id=off_id, contains=contains, processing=processing))
    return _drop_qualifiers(out, dropped)


def map_entries(r: OffRecord, dropped: list[str] | None = None) -> tuple[list[OffEntry] | None, str | None]:
    """OFF's parsed tree when it has one, without parser fragments (collected in `dropped`). A label text that
    OFF did not parse becomes one unparsed entry, so it is shown and counted rather than silently treated as
    "no ingredient list"."""
    picked = pick_language(r.texts, r.lang)
    text = clean_text(picked[1]) if picked else None
    if r.tree:
        entries = _entries(r.tree, dropped if dropped is not None else [])
        if entries:
            return entries, text
    if text:
        return [OffEntry(text=text)], text
    return None, None


# ---------------------------------------------------------------------------


# OFF label tags that are diet marks on the pack (product-catalog, "Diet marks on the pack"). The FSSAI
# symbols are the green dot (vegetarian) and the brown dot (non-vegetarian). "en:green-dot" is not one: it is
# the European packaging-recycling mark (Der Grüne Punkt).
DIET_MARKS = {
    "en:green-dot-india": "vegetarian",
    "en:vegetarian": "vegetarian",
    "en:brown-dot-india": "non-vegetarian",
    "en:non-vegetarian": "non-vegetarian",
    "en:vegan": "vegan",
}


def diet_marks(labels: Iterable[str]) -> list[str]:
    return sorted({DIET_MARKS[tag] for tag in labels if tag in DIET_MARKS})


def map_record(
    r: OffRecord, fetched_at: str, category_rules: Mapping[str, CategoryRule] | None = None
) -> MappedProduct | Skipped:
    # A product with no name falls back to its generic name ("Roasted chana") rather than being skipped.
    name = ""
    for values in (r.names, r.generic_names):
        picked = pick_language(values, r.lang)
        if name := clean_text(picked[1]) if picked else "":
            break
    if not name:
        return Skipped(r.code, "no-name")
    brand = clean_text((r.brands or "").split(",")[0]) or None
    category = map_category(r.categories, category_rules) if category_rules is not None else OTHER
    if looks_like_cosmetic(r.texts.values()):
        category = NON_FOOD
    quantity = parse_quantity(r)
    drink = (quantity is not None and quantity[1] == "ml") or category == DRINK_CATEGORY
    dropped: list[str] = []
    entries, text = map_entries(r, dropped)
    return MappedProduct(
        id=f"off-{r.code}",
        gtin=r.code,
        name=name,
        brand=brand,
        category=category,
        net_quantity=quantity,
        nutrition=map_nutrition(r, "100ml" if drink else "100g"),
        entries=entries,
        ingredients_text=text,
        allergens=r.allergens,
        traces=r.traces,
        analysis=r.analysis,
        diet_marks=diet_marks(r.labels),
        off_categories=r.categories,
        nova_group=r.nova_group,
        popularity=r.popularity,
        url=OFF_PRODUCT_URL.format(code=r.code),
        fetched_at=fetched_at,
        dropped_fragments=len(dropped),
    )
