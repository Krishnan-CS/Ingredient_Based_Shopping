"""Open Food Facts bulk export: download it, then extract the Indian products as a dated snapshot.

    python -m app.ingest.off_export download            # food.parquet (~7.8 GB) into OFF_EXPORT_DIR
    python -m app.ingest.off_export extract             # India extract → data/raw/openfoodfacts/<export-date>/
    python -m app.ingest.off_export extract --remote    # read the export over HTTP instead of downloading it

The export is OFF's Parquet dump on Hugging Face (openfoodfacts/product-database). The download resumes
after an interruption and is skipped when the remote file has not changed. Data © Open Food Facts
contributors, under the Open Database License (ODbL).
"""

from __future__ import annotations

import argparse
import gzip
import json
import logging
import os
import shutil
import sys
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import httpx

from app.settings import REPO_ROOT

log = logging.getLogger("app.ingest.off_export")

DATASET = "openfoodfacts/product-database"
EXPORT_URL = f"https://huggingface.co/datasets/{DATASET}/resolve/main/food.parquet"
DATASET_API = f"https://huggingface.co/api/datasets/{DATASET}"
TAXONOMY_URL = "https://static.openfoodfacts.org/data/taxonomies/ingredients.json"
USER_AGENT = "IngredientShoppingPrototype/0.1 (offline catalog import)"
LICENCE = "Open Database License (ODbL) 1.0, © Open Food Facts contributors"
CHUNK = 8 * 1024 * 1024
TAXONOMY_FILE = "ingredients-taxonomy.json.gz"
ADDITIVES_URL = "https://static.openfoodfacts.org/data/taxonomies/additives.json"
ADDITIVES_FILE = "additives-taxonomy.json.gz"
"""OFF's additives taxonomy: names, classes and vegetarian/vegan flags (scripts/build-vocabulary.py reads it)."""

# Only these columns are kept in the India extract (design.md, decision 1).
COLUMNS = (
    "code",
    "lang",
    "product_name",
    "generic_name",
    "brands",
    "quantity",
    "product_quantity",
    "product_quantity_unit",
    "ingredients_text",
    "ingredients",
    "ingredients_tags",
    "ingredients_analysis_tags",
    "labels_tags",
    "allergens_tags",
    "traces_tags",
    "nutriments",
    "nutrition_data_per",
    "nova_group",
    "categories_tags",
    "countries_tags",
    "unique_scans_n",
    "popularity_key",
    "last_modified_t",
)
INDIA = "list_contains(countries_tags, 'en:india')"
OBSOLETE = "coalesce(obsolete, false)"


def export_dir() -> Path:
    return Path(os.environ.get("OFF_EXPORT_DIR") or REPO_ROOT / "data" / "off-export")


def raw_dir() -> Path:
    return Path(os.environ.get("RAW_DATA_DIR") or REPO_ROOT / "data" / "raw" / "openfoodfacts")


@dataclass
class RemoteInfo:
    url: str
    etag: str
    """Content hash of the file (Hugging Face's x-linked-etag)."""
    size: int
    revision: str
    """Dataset commit the file comes from."""
    exported_at: str
    """When the dataset was last updated (ISO 8601)."""


def remote_info(client: httpx.Client) -> RemoteInfo:
    head = client.head(EXPORT_URL, follow_redirects=False)
    if head.status_code not in (200, 302):
        head.raise_for_status()
    etag = (head.headers.get("x-linked-etag") or head.headers.get("etag") or "").strip('"')
    size = int(head.headers.get("x-linked-size") or head.headers.get("content-length") or 0)
    revision = head.headers.get("x-repo-commit", "")
    meta = client.get(DATASET_API).json()
    return RemoteInfo(EXPORT_URL, etag, size, revision or meta.get("sha", ""), meta.get("lastModified", ""))


def download(client: httpx.Client | None = None, target_dir: Path | None = None) -> Path:
    """Fetch food.parquet. Resumes a partial download; does nothing when the local copy is current."""
    own = client is None
    client = client or httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=httpx.Timeout(60, read=300))
    try:
        d = target_dir or export_dir()
        d.mkdir(parents=True, exist_ok=True)
        target, part, meta_path = d / "food.parquet", d / "food.parquet.part", d / "food.parquet.json"
        info = remote_info(client)
        if target.exists() and meta_path.exists():
            local = json.loads(meta_path.read_text())
            if local.get("etag") == info.etag and target.stat().st_size == info.size:
                log.info("food.parquet is current (revision %s); nothing to download.", info.revision[:12])
                fetch_missing_taxonomies(client, d)
                return target
        # A partial file is only resumed if it belongs to the same remote version.
        part_meta = d / "food.parquet.part.json"
        if part.exists() and (not part_meta.exists() or json.loads(part_meta.read_text()).get("etag") != info.etag):
            part.unlink()
        part_meta.write_text(json.dumps(asdict(info)))
        offset = part.stat().st_size if part.exists() else 0
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        log.info("Downloading food.parquet (%.1f GB) from byte %d …", info.size / 1e9, offset)
        with client.stream("GET", EXPORT_URL, headers=headers, follow_redirects=True) as res:
            if offset and res.status_code != 206:
                offset = 0  # server ignored the range: start again
                part.unlink(missing_ok=True)
            res.raise_for_status()
            done, next_report = offset, offset + 500_000_000
            with part.open("ab") as f:
                for chunk in res.iter_bytes(CHUNK):
                    f.write(chunk)
                    done += len(chunk)
                    if done >= next_report:
                        log.info("  %.1f / %.1f GB", done / 1e9, info.size / 1e9)
                        next_report += 500_000_000
        if part.stat().st_size != info.size:
            raise RuntimeError(f"Download incomplete: {part.stat().st_size} of {info.size} bytes; run again to resume.")
        part.replace(target)
        meta_path.write_text(json.dumps({**asdict(info), "downloadedAt": datetime.now(UTC).isoformat()}, indent=2))
        part_meta.unlink(missing_ok=True)
        log.info("Saved %s", target)
        fetch_taxonomy(client, d / TAXONOMY_FILE)
        fetch_taxonomy(client, d / ADDITIVES_FILE, ADDITIVES_URL)
        return target
    finally:
        if own:
            client.close()


def fetch_missing_taxonomies(client: httpx.Client, d: Path) -> None:
    if not (d / TAXONOMY_FILE).exists():
        fetch_taxonomy(client, d / TAXONOMY_FILE)
    if not (d / ADDITIVES_FILE).exists():
        fetch_taxonomy(client, d / ADDITIVES_FILE, ADDITIVES_URL)


def fetch_taxonomy(client: httpx.Client, target: Path, url: str = TAXONOMY_URL) -> Path:
    """Save an OFF taxonomy (gzipped) so lookups are reproducible offline."""
    res = client.get(url, follow_redirects=True)
    res.raise_for_status()
    json.loads(res.content)  # refuse to save something that is not the taxonomy
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as f:
        f.write(res.content)
    return target


@dataclass
class ExtractResult:
    snapshot_dir: Path
    meta: dict[str, object]


def extract(
    source: str,
    info: RemoteInfo,
    taxonomy: Path,
    out_root: Path | None = None,
    con: duckdb.DuckDBPyConnection | None = None,
    additives: Path | None = None,
) -> ExtractResult:
    """Select India-tagged, non-obsolete products from `source` (a Parquet path or hf:// / https:// URL).

    Writes `<out_root>/<export-date>/india.parquet`, the taxonomies and `meta.json`. The export date is the
    dataset's last-modified date, so extracting the same export twice gives the same snapshot directory.
    """
    con = con or connect()
    export_date = (info.exported_at or datetime.now(UTC).isoformat())[:10]
    snapshot = (out_root or raw_dir()) / export_date
    snapshot.mkdir(parents=True, exist_ok=True)
    src = f"read_parquet('{_sql_str(source)}')"
    india_total, obsolete = con.sql(
        f"SELECT count(*), count(*) FILTER (WHERE {OBSOLETE}) FROM {src} WHERE {INDIA}"
    ).fetchone() or (0, 0)
    target = snapshot / "india.parquet"
    tmp = snapshot / "india.parquet.tmp"
    con.sql(
        f"COPY (SELECT {', '.join(COLUMNS)} FROM {src} WHERE {INDIA} AND NOT {OBSOLETE} ORDER BY code) "
        f"TO '{_sql_str(str(tmp))}' (FORMAT parquet, COMPRESSION zstd)"
    )
    tmp.replace(target)
    extracted = (con.sql(f"SELECT count(*) FROM read_parquet('{_sql_str(str(target))}')").fetchone() or (0,))[0]
    files = {"products": target.name, "taxonomy": TAXONOMY_FILE}
    for given, name, key in ((taxonomy, TAXONOMY_FILE, "taxonomy"), (additives, ADDITIVES_FILE, "additives")):
        if given is None:
            continue
        if given.resolve() != (snapshot / name).resolve():
            shutil.copyfile(given, snapshot / name)
        files[key] = name
    meta: dict[str, object] = {
        "source": "Open Food Facts",
        "dataset": DATASET,
        "url": info.url,
        "revision": info.revision,
        "exportedAt": info.exported_at,
        "extractedAt": datetime.now(UTC).isoformat(timespec="seconds"),
        "licence": LICENCE,
        "licenceUrl": "https://opendatacommons.org/licenses/odbl/1-0/",
        "attribution": "https://world.openfoodfacts.org",
        "filter": f"{INDIA} AND NOT {OBSOLETE}",
        "counts": {"indiaTagged": india_total, "obsolete": obsolete, "extracted": extracted},
        "files": files,
        "columns": list(COLUMNS),
    }
    (snapshot / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    log.info(
        "India extract: %d tagged, %d obsolete skipped, %d extracted → %s", india_total, obsolete, extracted, snapshot
    )
    return ExtractResult(snapshot, meta)


def connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    if ext_dir := os.environ.get("DUCKDB_EXTENSION_DIR"):
        con.execute("SET extension_directory = ?", [ext_dir])
    return con


def _sql_str(value: str) -> str:
    return value.replace("'", "''")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("download", help="download food.parquet (resumable, skipped when unchanged)")
    ex = sub.add_parser("extract", help="write the India extract as a dated snapshot")
    ex.add_argument("--remote", action="store_true", help="read the export over HTTP instead of the downloaded copy")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO lines print signed download URLs
    if args.command == "download":
        download()
    elif args.command == "extract":
        with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60) as client:
            if args.remote:
                info = remote_info(client)
                source = f"hf://datasets/{DATASET}@{info.revision}/food.parquet" if info.revision else EXPORT_URL
                taxonomy = fetch_taxonomy(client, export_dir() / TAXONOMY_FILE)
                fetch_taxonomy(client, export_dir() / ADDITIVES_FILE, ADDITIVES_URL)
            else:
                d = export_dir()
                if not (d / "food.parquet").exists():
                    parser.error(f"{d / 'food.parquet'} not found: run `download` first, or use --remote")
                info = RemoteInfo(
                    **{
                        k: v
                        for k, v in json.loads((d / "food.parquet.json").read_text()).items()
                        if k in RemoteInfo.__dataclass_fields__
                    }
                )
                source = str(d / "food.parquet")
                taxonomy = d / TAXONOMY_FILE
                fetch_missing_taxonomies(client, d)
        extract(source, info, taxonomy, additives=export_dir() / ADDITIVES_FILE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
