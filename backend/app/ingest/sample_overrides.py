"""Write the sample catalog's curated fields as overrides, so its corrections also apply in the India catalog.

    python -m app.ingest.sample_overrides [--check]

For each product in src/data/products.json, its saved OFF snapshot (data/raw/openfoodfacts/<date>/<gtin>.json)
is mapped, and every curated field that differs from the mapped value is written to
src/data/curation/overrides/<gtin>.json. The ingredient list is always written: the sample's lists are
hand-structured. Run again after editing products.json; `--check` fails if any override is out of date.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from app.ingest.off_map import MappedProduct, map_record, record_from_api
from app.ingest.overrides import OVERRIDES_DIR
from app.settings import REPO_ROOT

PRODUCTS = REPO_ROOT / "src" / "data" / "products.json"
SNAPSHOTS = REPO_ROOT / "data" / "raw" / "openfoodfacts"
COMMENT = "Curated sample product (src/data/products.json). Regenerate: python -m app.ingest.sample_overrides"


def latest_snapshot(gtin: str, root: Path = SNAPSHOTS) -> Path:
    found = sorted(root.glob(f"*/{gtin}.json"))
    if not found:
        raise FileNotFoundError(f"No saved OFF snapshot for {gtin} under {root}")
    return found[-1]


def map_snapshot(path: Path) -> MappedProduct:
    body = json.loads(path.read_text())
    product = {**body.get("product", body), "code": body.get("code") or path.stem}
    result = map_record(record_from_api(product), path.parent.name)
    if not isinstance(result, MappedProduct):
        raise ValueError(f"{path}: {result.reason}")
    return result


def _entry(e: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {"text": e["text"]}
    if e.get("id"):
        out["id"] = e["id"]
    if e.get("contains"):
        out["contains"] = [_entry(c) for c in e["contains"]]
    return out


def override_for(curated: dict[str, Any], mapped: MappedProduct) -> dict[str, Any]:
    out: dict[str, Any] = {"$comment": COMMENT}
    if curated["name"] != mapped.name:
        out["name"] = curated["name"]
    if curated["brand"] != mapped.brand:
        out["brand"] = curated["brand"]
    out["category"] = curated["category"]  # API snapshots carry no OFF categories
    q = curated.get("netQuantity")
    if q and (q["value"], q["unit"]) != mapped.net_quantity:
        out["netQuantity"] = q
    if curated.get("notes"):
        out["notes"] = curated["notes"]
    out["ingredients"] = [_entry(e) for e in curated["ingredients"]]
    return out


def build() -> dict[str, str]:
    """gtin → file content."""
    files: dict[str, str] = {}
    for curated in json.loads(PRODUCTS.read_text()):
        gtin = curated["gtin"]
        override = override_for(curated, map_snapshot(latest_snapshot(gtin)))
        files[gtin] = json.dumps(override, indent=2, ensure_ascii=False) + "\n"
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="fail if any override differs from products.json")
    args = parser.parse_args(argv)
    files = build()
    stale = [
        g
        for g, text in files.items()
        if not (OVERRIDES_DIR / f"{g}.json").exists() or (OVERRIDES_DIR / f"{g}.json").read_text() != text
    ]
    if args.check:
        if stale:
            print(f"Out of date: {', '.join(stale)}. Run: python -m app.ingest.sample_overrides")
            return 1
        print(f"{len(files)} sample overrides up to date.")
        return 0
    OVERRIDES_DIR.mkdir(parents=True, exist_ok=True)
    for gtin, text in files.items():
        (OVERRIDES_DIR / f"{gtin}.json").write_text(text)
    print(f"Wrote {len(files)} overrides ({len(stale)} changed) to {OVERRIDES_DIR.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
