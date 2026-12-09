"""Ask: schema, prompt, model client, name resolution, one-off preferences, endpoints and privacy.

The model is never called here: the API tests use a fake interpreter and the client tests an httpx.MockTransport.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import Engine, text

from app.ask.ollama import AskUnavailable, OllamaInterpreter
from app.ask.prompt import EXAMPLES, NUTRIENT_PRESETS, system_prompt
from app.ask.resolve import resolve
from app.ask.schema import Interpretation, exclusion_terms, output_format, quick_exclusions
from app.domain.match import NUTRIENT_BOUNDS
from app.domain.normalize import normalize
from app.domain.shelves import load_shelves
from app.ingest.load import load_build
from app.ingest.pipeline import build_snapshot
from app.main import create_app
from app.recommend.profile import RecProfile
from app.settings import REPO_ROOT

from .off_fixture import write_snapshot
from .test_recommend import NAMKEEN, OAT, PEANUT, RAGI, ROWS, TRACE, VOCAB_JSON, VOCABULARY, order, profile

API = "/api/v1"
SHELF_IDS = [s.id for s in load_shelves()]


# --- 2.1 schema ---------------------------------------------------------------


def test_schema_lists_every_shelf_and_rejects_unknown() -> None:
    shelf = output_format()["properties"]["shelf"]
    enum = next(x["enum"] for x in shelf["anyOf"] if "enum" in x)
    assert enum == SHELF_IDS
    assert Interpretation.model_validate({"shelf": "muesli-granola"}).shelf == "muesli-granola"
    with pytest.raises(ValidationError):
        Interpretation.model_validate({"shelf": "rockets"})


def test_schema_closed_sets() -> None:
    props = output_format()["properties"]
    assert props["exclusions"]["items"]["enum"] == list(exclusion_terms())
    assert set(props["nutrients"]["properties"]) == set(NUTRIENT_BOUNDS)
    assert "$ref" not in json.dumps(output_format())
    with pytest.raises(ValidationError):
        Interpretation.model_validate({"diet": "keto"})
    with pytest.raises(ValidationError):
        Interpretation.model_validate({"nutrients": {"calories_max": 100}})


# --- 2.2 prompt ---------------------------------------------------------------


def test_prompt_has_every_shelf_and_preset_and_is_short() -> None:
    prompt = system_prompt()
    for s in load_shelves():
        assert f"{s.id}: {s.label}" in prompt
    for x in quick_exclusions()["exclusions"]:
        assert f"{x['id']}: {x['label']}" in prompt
    for key, value in NUTRIENT_PRESETS.items():
        assert f"{key} " in prompt and f"-> {value:g}" in prompt
    assert "added_sugar_max" in prompt
    assert quick_exclusions()["presets"]["fewer-additives"]["description"] in prompt
    assert len(prompt) / 4 < 2000, f"about {len(prompt) // 4} tokens"


def test_nutrient_presets_match_the_web_app() -> None:
    source = (REPO_ROOT / "src" / "ui" / "nutrients.ts").read_text()
    web = {k: float(v) for k, v in re.findall(r"\{ bound: '(\w+)', value: ([\d.]+) \}", source)}
    assert web == {k: float(v) for k, v in NUTRIENT_PRESETS.items()}


def test_worked_examples_fit_the_schema() -> None:
    assert len(EXAMPLES) >= 6
    for _, answer in EXAMPLES:
        Interpretation.model_validate(answer)


# --- 2.3 model client -----------------------------------------------------------

VALID = json.dumps({"shelf": "biscuits-cookies", "avoid": ["maida"]})


def ollama(replies: list[Any], seen: list[dict[str, Any]] | None = None) -> OllamaInterpreter:
    """A client whose transport answers with `replies` in turn: a str is the model's content, an exception is
    raised."""
    queue = list(replies)

    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(json.loads(request.content))
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return httpx.Response(200, json={"message": {"role": "assistant", "content": reply}})

    return OllamaInterpreter("http://ollama.test", "test-model", transport=httpx.MockTransport(handler))


def test_client_valid_reply() -> None:
    seen: list[dict[str, Any]] = []
    result = ollama([VALID], seen).interpret("maida free biscuits")
    assert result.shelf == "biscuits-cookies" and result.avoid == ["maida"]
    body = seen[0]
    assert body["model"] == "test-model"
    assert body["format"] == output_format()
    assert body["options"]["temperature"] == 0
    assert body["think"] is False and body["stream"] is False and body["keep_alive"] == "30m"
    assert body["messages"][0]["role"] == "system" and body["messages"][-1]["content"] == "maida free biscuits"


def test_client_retries_once_with_the_validation_error() -> None:
    seen: list[dict[str, Any]] = []
    result = ollama(['{"shelf": "rockets"}', VALID], seen).interpret("maida free biscuits")
    assert result.shelf == "biscuits-cookies"
    assert len(seen) == 2
    retry = seen[1]["messages"]
    assert retry[-2] == {"role": "assistant", "content": '{"shelf": "rockets"}'}
    assert "shelf" in retry[-1]["content"] and "invalid" in retry[-1]["content"]


def test_client_invalid_twice() -> None:
    with pytest.raises(AskUnavailable):
        ollama(["not json", '{"diet": "keto"}']).interpret("x")


def test_client_timeout() -> None:
    with pytest.raises(AskUnavailable, match="in time"):
        ollama([httpx.ReadTimeout("slow")]).interpret("x")


def test_client_connection_refused() -> None:
    with pytest.raises(AskUnavailable, match="not reachable"):
        ollama([httpx.ConnectError("refused")]).interpret("x")


def test_client_model_missing() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "model not found"})

    client = OllamaInterpreter("http://ollama.test", "m", transport=httpx.MockTransport(handler))
    with pytest.raises(AskUnavailable):
        client.interpret("x")


# --- 2.4 name resolution ----------------------------------------------------------


def _lookup() -> dict[str, str]:
    out: dict[str, str] = {}
    for term in [*VOCAB_JSON["ingredients"], *VOCAB_JSON["groups"]]:
        for name in [term["name"], *(term.get("synonyms") or [])]:
            out.setdefault(normalize(name), term["id"])
    return out


def test_resolve_maida() -> None:
    r = resolve(Interpretation(shelf="biscuits-cookies", avoid=["Maida"]), _lookup())  # type: ignore[arg-type]
    assert r.avoid == ["refined-wheat-flour"] and r.not_understood == []


def test_resolve_unknown_name_is_not_guessed() -> None:
    r = resolve(Interpretation(avoid=["xanthophyllum"]), _lookup())
    assert r.avoid == [] and r.not_understood == ["xanthophyllum"]


def test_resolve_conflict_goes_to_avoid() -> None:
    r = resolve(Interpretation(include=["oats"], prefer=["oat"], avoid=["rolled oats"]), _lookup())
    assert r.avoid == ["oats"] and r.include == [] and r.prefer == []


def test_resolve_plural_and_exclusions() -> None:
    r = resolve(
        Interpretation(prefer=["almond"], exclusions=["palm-oil"], fewer_additives=True),  # type: ignore[list-item]
        _lookup(),
    )
    assert r.prefer == ["almonds"]
    assert r.avoid == ["palm-oil-group"] and r.fewer_additives


# --- 3.1 merged one-off profile ----------------------------------------------------


def test_merge_one_off_only() -> None:
    one_off = RecProfile(prefer=("millets",), limit=("added-sugars",))
    assert RecProfile.merge(None, one_off) == one_off


def test_merge_keeps_saved_hard_rules() -> None:
    saved = RecProfile(diet="vegetarian", avoid=("peanuts",), prefer=("rice",), goals=("low-sugar",))
    merged = RecProfile.merge(saved, RecProfile(diet="vegan", avoid=("palm-oil",), prefer=("oats", "peanuts")))
    assert merged == RecProfile(diet="vegetarian", avoid=("peanuts", "palm-oil"), prefer=("oats",))
    assert RecProfile.merge(RecProfile(avoid=("peanuts",)), RecProfile(diet="vegan")).diet == "vegan"


# --- 3.2 endpoints ------------------------------------------------------------------


class FakeInterpreter:
    model = "fake-model"

    def __init__(self, answer: Interpretation | Exception) -> None:
        self.answer = answer
        self.calls: list[str] = []

    def interpret(self, request: str) -> Interpretation:
        self.calls.append(request)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


@pytest.fixture
def loaded(clean_db: Engine, tmp_path: Path) -> Engine:
    directory = write_snapshot(tmp_path / "2026-12-01", ROWS)
    load_build(clean_db, build_snapshot(directory, VOCABULARY, VOCAB_JSON, overrides_dir=tmp_path / "none"))
    return clean_db


def make_client(api_db: Engine, interpreter: Any) -> TestClient:
    app = create_app(api_db)
    app.state.interpreter = interpreter
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def fake() -> FakeInterpreter:
    return FakeInterpreter(
        Interpretation(
            shelf="biscuits-cookies",  # type: ignore[arg-type]
            avoid=["groundnuts", "xanthophyllum"],
            prefer=["finger millet"],
            limit=["palm oil"],
            nutrients={"sugar_max": 20},  # type: ignore[arg-type]
            not_understood=["cheap"],
        )
    )


@pytest.fixture
def client(loaded: Engine, api_db: Engine, fake: FakeInterpreter) -> Iterator[TestClient]:
    with make_client(api_db, fake) as c:
        yield c


def test_ask(client: TestClient, fake: FakeInterpreter) -> None:
    res = client.post(f"{API}/ask", json={"query": "biscuits with ragi, no peanuts, cheap"})
    assert res.status_code == 200, res.text
    assert res.headers["cache-control"] == "private, no-store"
    body = res.json()
    assert fake.calls == ["biscuits with ragi, no peanuts, cheap"]
    assert body["interpretation"] == {
        "shelf": "biscuits-cookies",
        "include": [],
        "avoid": ["peanuts"],
        "prefer": ["ragi"],
        "limit": ["palm-oil"],
        "nutrients": {"sugar_max": 20.0},
        "diet": None,
        "fewerAdditives": False,
    }
    assert body["notUnderstood"] == ["cheap", "xanthophyllum"]
    assert body["recommended"] is True and body["savedPreferencesApplied"] is False
    ids = order(body["results"])
    assert ids[0] == RAGI and PEANUT not in ids and TRACE not in ids
    assert body["results"]["items"][0]["recommendation"]["reasons"]


def test_ask_length_limits(client: TestClient, fake: FakeInterpreter) -> None:
    for query in ["x" * 501, "", "   "]:
        res = client.post(f"{API}/ask", json={"query": query})
        assert res.status_code == 422, query
        assert res.json()["code"] == "invalid-parameter"
    assert client.post(f"{API}/ask", json={"query": "x" * 500}).status_code == 200
    assert len(fake.calls) == 1


def test_ask_unavailable(loaded: Engine, api_db: Engine) -> None:
    for interpreter in (None, FakeInterpreter(AskUnavailable("timeout"))):
        with make_client(api_db, interpreter) as c:
            res = c.post(f"{API}/ask", json={"query": "oats"})
            assert res.status_code == 503
            assert res.json()["code"] == "ask-unavailable"
            assert c.get(f"{API}/products").status_code == 200  # everything else keeps working


def test_ask_status(loaded: Engine, api_db: Engine, fake: FakeInterpreter) -> None:
    with make_client(api_db, None) as c:
        assert c.get(f"{API}/ask/status").json() == {"enabled": False, "model": None}
    with make_client(api_db, fake) as c:
        assert c.get(f"{API}/ask/status").json() == {"enabled": True, "model": "fake-model"}
    assert fake.calls == []


def results(client: TestClient, interpretation: dict[str, Any], **kw: Any) -> dict[str, Any]:
    res = client.post(f"{API}/ask/results", json={"interpretation": interpretation, "limit": 100}, **kw)
    assert res.status_code == 200, res.text
    assert res.headers["cache-control"] == "private, no-store"
    return res.json()


def test_results_without_the_model(client: TestClient, fake: FakeInterpreter) -> None:
    body = results(client, {"shelf": "biscuits-cookies", "include": ["oats"]})
    assert order(body["results"]) == [OAT]
    assert body["recommended"] is False  # no preferences: by name, as Browse lists them
    assert fake.calls == []


def test_results_report_unknown_terms_and_reject_bad_bounds(client: TestClient) -> None:
    body = results(client, {"avoid": ["no-such-term"], "shelf": "rockets"})
    assert body["results"]["ignoredTerms"] == ["no-such-term"]
    assert body["results"]["ignoredShelf"] == "rockets"
    res = client.post(f"{API}/ask/results", json={"interpretation": {"nutrients": {"calories_max": 5}}})
    assert res.status_code == 422


def test_one_off_only(client: TestClient, loaded: Engine) -> None:
    before = _userdata_rows(loaded)
    body = results(client, {"prefer": ["millets"], "limit": ["added-sugars"]})
    assert body["recommended"] is True
    ids = order(body["results"])
    assert ids[0] == NAMKEEN  # bajra (a millet), no added sugar: +3
    assert ids.index(RAGI) < ids.index(OAT)  # both have sugar; only ragi is a millet
    first = body["results"]["items"][0]["recommendation"]
    assert first["score"] == 3 and first["reasons"]
    assert _userdata_rows(loaded) == before


def test_saved_hard_rules_kept(client: TestClient, loaded: Engine) -> None:
    headers = profile(client, diet="vegetarian", avoid=["peanuts"], prefer=["rice"])
    before = _userdata_rows(loaded)
    body = results(client, {"prefer": ["oats"]}, headers=headers)
    assert body["savedPreferencesApplied"] is True
    items = body["results"]["items"]
    assert items and all(p["diets"]["vegetarian"] == "yes" for p in items)
    assert all("peanuts" not in p["composition"] for p in items)
    assert PEANUT not in order(body["results"]) and TRACE not in order(body["results"])
    assert order(body["results"])[0] == OAT  # oats raise the score; the saved Prefer (rice) is not used
    assert _userdata_rows(loaded) == before


def test_same_results_as_browse(client: TestClient) -> None:
    interpretation = {
        "shelf": "biscuits-cookies",
        "avoid": ["peanuts"],
        "prefer": ["oats"],
        "limit": ["added-sugars"],
        "nutrients": {"sugar_max": 25},
        "diet": "vegetarian",
        "fewerAdditives": True,
    }
    ask_page = results(client, interpretation)
    headers = profile(client, diet="vegetarian", avoid=["peanuts"], prefer=["oats"], limit=["added-sugars"])
    exclude = ["peanuts", *quick_exclusions()["presets"]["fewer-additives"]["termIds"]]
    browse = client.get(
        f"{API}/products",
        params={
            "order": "recommended",
            "limit": 100,
            "shelf": "biscuits-cookies",
            "ex": ",".join(exclude),
            "sugar_max": 25,
        },
        headers=headers,
    ).json()
    assert ask_page["results"]["items"]
    assert ask_page["results"] == browse


def _userdata_rows(engine: Engine) -> tuple[int, int, int]:
    with engine.connect() as conn:
        return tuple(  # type: ignore[return-value]
            conn.execute(text(f"SELECT count(*) FROM userdata.{name}")).scalar_one()
            for name in ("profile", "profile_preference", "profile_term")
        )


# --- 3.3 privacy --------------------------------------------------------------------


def test_request_text_is_never_logged(loaded: Engine, api_db: Engine, caplog: pytest.LogCaptureFixture) -> None:
    secret = "zebra-secret granola for my aunt Priyamvada"
    interpreter = ollama([json.dumps({"shelf": "rockets", "include": [secret]}), json.dumps({"avoid": [secret]})])
    caplog.set_level(logging.DEBUG)
    with make_client(api_db, interpreter) as c:
        res = c.post(f"{API}/ask", json={"query": secret})
        assert res.status_code == 200
        assert c.post(f"{API}/ask", json={"query": secret + "x" * 500}).status_code == 422
    assert caplog.records, "logging was captured"
    for word in ("zebra", "Priyamvada"):
        assert word not in caplog.text


# --- 5.1 evaluation set ----------------------------------------------------------------


def test_eval_set_fits_the_schema() -> None:
    from app.api.ask import AskFilters
    from app.ask.eval import load_eval_set

    cases = load_eval_set()
    assert len(cases) >= 40
    assert sum(c["split"] == "held-out" for c in cases) >= 10
    assert {c["split"] for c in cases} == {"train", "held-out"}
    assert len({c["request"] for c in cases}) == len(cases)
    prompt_examples = {request for request, _ in EXAMPLES}
    for case in cases:
        assert 1 <= len(case["request"]) <= 500
        assert case["request"] not in prompt_examples
        expected = dict(case["expected"])
        assert isinstance(expected.pop("notUnderstood"), list)
        filters = AskFilters.model_validate(expected)
        assert filters.shelf is None or filters.shelf in SHELF_IDS, case
        for term_id in [*filters.include, *filters.avoid, *filters.prefer, *filters.limit]:
            assert term_id in VOCABULARY.terms, (case["request"], term_id)
    kinds = {
        "diet": any(c["expected"]["diet"] for c in cases),
        "nutrients": any(c["expected"]["nutrients"] for c in cases),
        "exclusion": any("palm-oil-group" in c["expected"]["avoid"] for c in cases),
        "fewer additives": any(c["expected"]["fewerAdditives"] for c in cases),
        "unknown ingredient": any(c["expected"]["notUnderstood"] and c["expected"]["shelf"] for c in cases),
        "vague": any(not c["expected"]["shelf"] for c in cases),
        "hinglish": any(w in c["request"] for c in cases for w in ("bina", "jisme", "kam")),
    }
    assert all(kinds.values()), kinds


def test_eval_scoring() -> None:
    from app.ask.eval import Score

    score = Score()
    expected = {"shelf": "oats", "avoid": ["palm-oil-group"], "nutrients": {"protein_min": 10}, "notUnderstood": ["x"]}
    score.add("a", expected, {**expected, "notUnderstood": ["x y"]}, 1.0)
    score.add("b", expected, {"shelf": "oats", "avoid": ["palm-oil"], "nutrients": {}, "notUnderstood": []}, 3.0)
    score.add("c", expected, None, 2.0)
    report = score.report()
    assert report["exact_match"] == 0.333 and report["errors"] == 1
    assert report["fields"]["shelf"] == {"precision": 1.0, "recall": 0.667}
    assert report["fields"]["avoid"] == {"precision": 0.5, "recall": 0.333}
    assert report["not_understood_recall"] == 0.333
    assert report["latency_s"] == {"median": 2.0, "p95": 3.0}


def test_resolve_avoided_quick_exclusion_means_its_group() -> None:
    r = resolve(Interpretation(avoid=["palm oil", "Preservatives", "added sugar", "maida"]), _lookup())
    assert r.avoid == ["palm-oil-group", "preservative-additives", "added-sugars", "refined-wheat-flour"]


def test_think_switch_is_not_reported() -> None:
    reply = json.dumps({"not_understood": ["/no_think", "cheap /no_think"]})
    assert ollama([reply]).interpret("cheap oats").not_understood == ["cheap"]
