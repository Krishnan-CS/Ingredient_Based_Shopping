"""Download and extract of the OFF export, without the network (catalog-ingestion, "India extract")."""

from __future__ import annotations

import functools
import gzip
import http.server
import json
import threading
from pathlib import Path

import duckdb
import httpx
import pytest

from app.ingest import off_export
from app.ingest.off_export import RemoteInfo, extract

from .off_fixture import write_fixture

TAXONOMY = {"en:palm-olein": {"parents": ["en:palm-oil"]}}
ADDITIVES = {"en:e330": {"name": {"en": "E330 - Citric acid"}, "e_number": {"en": "330"}}}


class FakeHub:
    """Serves food.parquet's HEAD/GET, the dataset API and the taxonomy; records what was asked."""

    def __init__(self, body: bytes, etag: str = "abc") -> None:
        self.body, self.etag, self.gets, self.ranges = body, etag, 0, []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == off_export.DATASET_API:
            return httpx.Response(200, json={"sha": "rev1", "lastModified": "2026-12-01T09:00:00.000Z"})
        if url == off_export.TAXONOMY_URL:
            return httpx.Response(200, json=TAXONOMY)
        if url == off_export.ADDITIVES_URL:
            return httpx.Response(200, json=ADDITIVES)
        assert url == off_export.EXPORT_URL, url
        headers = {"x-linked-etag": f'"{self.etag}"', "x-linked-size": str(len(self.body)), "x-repo-commit": "rev1"}
        if request.method == "HEAD":
            return httpx.Response(302, headers=headers)
        self.gets += 1
        rng = request.headers.get("range")
        self.ranges.append(rng)
        if rng:
            start = int(rng.removeprefix("bytes=").rstrip("-"))
            return httpx.Response(206, content=self.body[start:])
        return httpx.Response(200, content=self.body)


def client_for(hub: FakeHub) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(hub))


def test_download_then_skip_when_unchanged(tmp_path: Path) -> None:
    hub = FakeHub(b"x" * 1000)
    target = off_export.download(client_for(hub), tmp_path)
    assert target.read_bytes() == hub.body
    assert json.loads((tmp_path / "food.parquet.json").read_text())["etag"] == "abc"
    assert json.loads(gzip.decompress((tmp_path / off_export.TAXONOMY_FILE).read_bytes())) == TAXONOMY
    assert json.loads(gzip.decompress((tmp_path / off_export.ADDITIVES_FILE).read_bytes())) == ADDITIVES
    off_export.download(client_for(hub), tmp_path)
    assert hub.gets == 1  # the second run made no download


def test_download_resumes_a_partial_file(tmp_path: Path) -> None:
    hub = FakeHub(b"0123456789" * 100)
    info = off_export.remote_info(client_for(hub))
    (tmp_path / "food.parquet.part").write_bytes(hub.body[:400])
    (tmp_path / "food.parquet.part.json").write_text(json.dumps({"etag": info.etag}))
    off_export.download(client_for(hub), tmp_path)
    assert hub.ranges == ["bytes=400-"]
    assert (tmp_path / "food.parquet").read_bytes() == hub.body


def test_partial_file_of_another_version_is_discarded(tmp_path: Path) -> None:
    hub = FakeHub(b"new" * 100, etag="new")
    (tmp_path / "food.parquet.part").write_bytes(b"old-bytes")
    (tmp_path / "food.parquet.part.json").write_text(json.dumps({"etag": "old"}))
    off_export.download(client_for(hub), tmp_path)
    assert hub.ranges == [None]
    assert (tmp_path / "food.parquet").read_bytes() == hub.body


def test_changed_remote_downloads_again(tmp_path: Path) -> None:
    off_export.download(client_for(FakeHub(b"v1" * 10, etag="v1")), tmp_path)
    hub = FakeHub(b"v2" * 20, etag="v2")
    off_export.download(client_for(hub), tmp_path)
    assert hub.gets == 1
    assert (tmp_path / "food.parquet").read_bytes() == hub.body


INFO = RemoteInfo(off_export.EXPORT_URL, "abc", 1, "rev1", "2026-12-01T09:00:00.000Z")


def taxonomy_file(tmp_path: Path) -> Path:
    path = tmp_path / "tax.json.gz"
    path.write_bytes(gzip.compress(json.dumps(TAXONOMY).encode()))
    return path


def test_extract_keeps_india_and_drops_obsolete(tmp_path: Path) -> None:
    source = write_fixture(tmp_path / "food.parquet")
    result = extract(str(source), INFO, taxonomy_file(tmp_path), tmp_path / "raw")
    snapshot = tmp_path / "raw" / "2026-12-01"
    assert result.snapshot_dir == snapshot
    codes = [r[0] for r in duckdb.sql(f"SELECT code FROM read_parquet('{snapshot / 'india.parquet'}')").fetchall()]
    assert codes == ["0000000000001", "0000000000002"]  # India only, obsolete dropped, sorted by code
    meta = json.loads((snapshot / "meta.json").read_text())
    assert meta["counts"] == {"indiaTagged": 3, "obsolete": 1, "extracted": 2}
    assert meta["source"] == "Open Food Facts"
    assert "ODbL" in meta["licence"]
    assert meta["url"] == off_export.EXPORT_URL
    assert meta["exportedAt"].startswith("2026-12-01")
    assert meta["revision"] == "rev1"
    assert (snapshot / off_export.TAXONOMY_FILE).exists()
    assert meta["files"] == {"products": "india.parquet", "taxonomy": off_export.TAXONOMY_FILE}
    columns = [
        r[0] for r in duckdb.sql(f"DESCRIBE SELECT * FROM read_parquet('{snapshot / 'india.parquet'}')").fetchall()
    ]
    assert columns == list(off_export.COLUMNS)  # selected columns only ("link", "obsolete" are gone)
    labels = duckdb.sql(f"SELECT DISTINCT labels_tags FROM read_parquet('{snapshot / 'india.parquet'}')").fetchall()
    assert labels == [(["en:green-dot-india"],)]  # pack diet marks are kept (improve-browsing)


def test_extract_twice_gives_the_same_rows(tmp_path: Path) -> None:
    source = write_fixture(tmp_path / "food.parquet")
    tax = taxonomy_file(tmp_path)
    first = extract(str(source), INFO, tax, tmp_path / "raw").snapshot_dir / "india.parquet"
    rows1 = duckdb.sql(f"SELECT * FROM read_parquet('{first}')").fetchall()
    extract(str(source), INFO, tax, tmp_path / "raw")
    assert duckdb.sql(f"SELECT * FROM read_parquet('{first}')").fetchall() == rows1


def _httpfs_available() -> bool:
    try:
        duckdb.sql("LOAD httpfs")
    except duckdb.Error:
        return False
    return True


@pytest.mark.skipif(not _httpfs_available(), reason="DuckDB httpfs extension not installed")
def test_remote_extract_matches_local(tmp_path: Path) -> None:
    serve_dir = tmp_path / "serve"
    serve_dir.mkdir()
    write_fixture(serve_dir / "food.parquet")
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(serve_dir))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/food.parquet"
        tax = taxonomy_file(tmp_path)
        remote = extract(url, INFO, tax, tmp_path / "remote").meta["counts"]
        local = extract(str(serve_dir / "food.parquet"), INFO, tax, tmp_path / "local").meta["counts"]
        assert remote == local == {"indiaTagged": 3, "obsolete": 1, "extracted": 2}
    finally:
        server.shutdown()


def test_extract_saves_the_additives_taxonomy(tmp_path: Path) -> None:
    source = write_fixture(tmp_path / "food.parquet")
    additives = tmp_path / off_export.ADDITIVES_FILE
    additives.write_bytes(gzip.compress(json.dumps(ADDITIVES).encode()))
    result = extract(str(source), INFO, taxonomy_file(tmp_path), tmp_path / "raw", additives=additives)
    assert result.meta["files"] == {
        "products": "india.parquet",
        "taxonomy": off_export.TAXONOMY_FILE,
        "additives": off_export.ADDITIVES_FILE,
    }
    saved = result.snapshot_dir / off_export.ADDITIVES_FILE
    assert json.loads(gzip.decompress(saved.read_bytes())) == ADDITIVES
