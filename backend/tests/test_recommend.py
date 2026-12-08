"""Recommendations: hard rules, scoring, reasons, recommended order, alternatives, fit, explicit input only."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from app.ingest.load import load_build
from app.ingest.pipeline import build_snapshot, load_vocabulary
from app.main import create_app

from .off_fixture import product_row, write_snapshot

API = "/api/v1"
VOCABULARY, VOCAB_JSON = load_vocabulary()


def nut(energy=450.0, protein=7.0, carbs=60.0, sugars=10.0, fat=15.0, sat=3.0, sodium_mg=300.0, fibre=None):
    values = {
        "energy-kcal": energy,
        "proteins": protein,
        "carbohydrates": carbs,
        "sugars": sugars,
        "fat": fat,
        "saturated-fat": sat,
        "sodium": None if sodium_mg is None else sodium_mg / 1000,
        "fiber": fibre,
    }
    return [
        {"name": k, "value": v, "100g": v, "serving": None, "unit": "g"} for k, v in values.items() if v is not None
    ]


def biscuit(code: str, name: str, words: list[str], **kw: Any) -> dict[str, object]:
    kw.setdefault("categories_tags", ["en:snacks", "en:biscuits"])
    kw.setdefault("nutriments", nut())
    return product_row(code, name, [{"text": w} for w in words], **kw)


ROWS = [
    biscuit(
        "8900000000101",
        "Ragi Biscuit",
        ["Ragi", "Sugar", "Salt"],
        nutriments=nut(sugars=3, sodium_mg=100, sat=1, protein=25, energy=400, fibre=7),
    ),
    biscuit(
        "8900000000102",
        "Plain Biscuit",
        ["Refined wheat flour", "Sugar", "Palm oil"],
        nutriments=nut(sugars=30, sodium_mg=700, sat=9, fibre=1),
    ),
    biscuit("8900000000103", "Oat Biscuit", ["Oats", "Sugar"], nutriments=nut(sugars=10)),
    biscuit("8900000000104", "Peanut Cookie", ["Refined wheat flour", "Peanuts", "Sugar"]),
    biscuit("8900000000105", "Kokum Biscuit", ["Refined wheat flour", "Kokum"]),  # partial label
    biscuit("8900000000106", "Trace Biscuit", ["Refined wheat flour", "Sugar"], traces_tags=["en:peanuts"]),
    biscuit("8900000000107", "Egg Biscuit", ["Refined wheat flour", "Egg", "Sugar"]),
    # Identical labels: only NOVA, popularity, name and id tell them apart.
    biscuit("8900000000108", "Tie B", ["Rice", "Salt"], nova_group=3, unique_scans_n=5),
    biscuit("8900000000109", "Tie A", ["Rice", "Salt"], nova_group=3, unique_scans_n=5),
    biscuit("8900000000110", "Tie Popular", ["Rice", "Salt"], nova_group=3, unique_scans_n=50),
    biscuit("8900000000111", "Tie Less Processed", ["Rice", "Salt"], nova_group=1, unique_scans_n=1),
    biscuit("8900000000112", "Tie Unknown Nova", ["Rice", "Salt"], nova_group=None, unique_scans_n=500),
    product_row(
        "8900000000201",
        "Millet Namkeen",
        [{"text": "Bajra"}, {"text": "Salt"}],
        categories_tags=["en:snacks"],
        nutriments=nut(sugars=1),
    ),
]
RAGI, PLAIN, OAT, PEANUT, KOKUM, TRACE, EGG = (f"off-89000000001{i:02d}" for i in range(1, 8))
NAMKEEN = "off-8900000000201"


@pytest.fixture
def client(clean_db: Engine, api_db: Engine, tmp_path: Path) -> Iterator[TestClient]:
    directory = write_snapshot(tmp_path / "2026-12-01", ROWS)
    load_build(clean_db, build_snapshot(directory, VOCABULARY, VOCAB_JSON, overrides_dir=tmp_path / "none"))
    with TestClient(create_app(api_db), raise_server_exceptions=False) as c:
        yield c


def profile(client: TestClient, **preferences: Any) -> dict[str, str]:
    token = client.post(f"{API}/profiles").json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    res = client.put(f"{API}/profiles/me", json=preferences, headers=headers)
    assert res.status_code == 200, res.text
    return headers


def recommended(client: TestClient, headers: dict[str, str], **params: Any) -> dict[str, Any]:
    res = client.get(f"{API}/products", params={"order": "recommended", "limit": 100, **params}, headers=headers)
    assert res.status_code == 200, res.text
    assert res.headers["cache-control"] == "private, no-store"
    return res.json()


def order(body: dict[str, Any]) -> list[str]:
    return [p["id"] for p in body["items"]]


def reasons_of(body: dict[str, Any], product_id: str) -> list[dict[str, Any]]:
    return next(p for p in body["items"] if p["id"] == product_id)["recommendation"]["reasons"]


# --- 6.1 eligibility and scoring --------------------------------------------


def test_preferred_ingredient_ranks_higher(client: TestClient) -> None:
    body = recommended(client, profile(client, prefer=["millets"]))
    # Ragi (biscuit) and bajra (namkeen) are both millets: those two lead, everything else scores 0.
    assert set(order(body)[:2]) == {RAGI, NAMKEEN}
    assert [p["recommendation"]["score"] for p in body["items"][:3]] == [3, 3, 0]


def test_limited_ingredient_ranks_lower(client: TestClient) -> None:
    ids = order(recommended(client, profile(client, limit=["added-sugars"])))
    assert ids.index("off-8900000000108") < ids.index(OAT)  # no sugar listed vs sugar


@pytest.mark.parametrize(
    ("goal", "better", "worse"),
    [
        ("low-sugar", RAGI, PLAIN),
        ("low-sodium", RAGI, PLAIN),
        ("low-sat-fat", RAGI, PLAIN),
        ("high-protein", RAGI, PLAIN),
        ("high-fibre", RAGI, PLAIN),
    ],
)
def test_each_goal_ranks_the_better_product_higher(client: TestClient, goal: str, better: str, worse: str) -> None:
    ids = order(recommended(client, profile(client, nutritionGoals=[goal])))
    assert ids.index(better) < ids.index(worse)


def test_unknown_nutrient_is_neutral(client: TestClient) -> None:
    body = recommended(client, profile(client, nutritionGoals=["high-fibre"]))
    oat = next(p for p in body["items"] if p["id"] == OAT)  # fibre unknown
    assert oat["recommendation"]["score"] == 0
    assert not [r for r in oat["recommendation"]["reasons"] if r.get("goal") == "high-fibre"]
    plain = next(p for p in body["items"] if p["id"] == PLAIN)  # 1 g fibre: known, not high, never "poor"
    assert plain["recommendation"]["score"] == 0


def test_tie_break_order(client: TestClient) -> None:
    ids = [
        i
        for i in order(recommended(client, profile(client, prefer=["rice"])))
        if i.startswith("off-890000000011") or i in ("off-8900000000108", "off-8900000000109")
    ]
    # Lower NOVA first, unknown NOVA last; then more popular; then name; then id.
    assert ids == [
        "off-8900000000111",
        "off-8900000000110",
        "off-8900000000109",
        "off-8900000000108",
        "off-8900000000112",
    ]


def test_same_request_gives_the_same_order(client: TestClient) -> None:
    headers = profile(client, prefer=["rice"], nutritionGoals=["low-sugar"])
    assert recommended(client, headers) == recommended(client, headers)


def test_hard_rules(client: TestClient) -> None:
    ids = order(recommended(client, profile(client, diet="vegetarian", avoid=["peanuts"])))
    assert KOKUM not in ids  # partial label
    assert PEANUT not in ids  # avoided ingredient
    assert TRACE not in ids  # "may contain peanuts"
    assert EGG not in ids  # not vegetarian
    assert RAGI in ids and OAT in ids


def test_unknown_diet_is_not_eligible(client: TestClient) -> None:
    # Kokum Biscuit's recognised ingredients are vegetarian, but its label is partial: diet unknown.
    detail = client.get(f"{API}/products/{KOKUM}").json()
    assert detail["diets"]["vegetarian"] == "unknown"
    assert KOKUM not in order(recommended(client, profile(client, diet="vegetarian")))


# --- 6.2 reasons --------------------------------------------------------------


def test_reason_structures(client: TestClient) -> None:
    headers = profile(
        client,
        diet="vegan",
        avoid=["palm-oil"],
        prefer=["millets"],
        limit=["salt"],
        nutritionGoals=["low-sugar", "high-fibre"],
    )
    reasons = reasons_of(recommended(client, headers), RAGI)
    by_kind = {r["kind"]: r for r in reasons}
    assert by_kind["diet"]["text"].startswith("Fits your vegan diet")
    assert by_kind["prefer"] == {**by_kind["prefer"], "termId": "millets", "text": "Contains millets, which you prefer"}
    sugar = next(r for r in reasons if r.get("goal") == "low-sugar")
    assert (sugar["kind"], sugar["value"], sugar["unit"], sugar["basis"]) == ("goal-met", 3, "g", "100g")
    assert sugar["text"] == "Low sugar: 3 g per 100 g"
    assert by_kind["avoid"]["text"] == "Palm oil is not listed on the label"
    assert by_kind["limit"]["text"] == "Contains salt, which you limit"


def test_goal_missed_reason(client: TestClient) -> None:
    reasons = reasons_of(recommended(client, profile(client, nutritionGoals=["low-sugar"])), PLAIN)
    assert {"kind": "goal-missed", "text": "High in sugar: 30 g per 100 g"}.items() <= reasons[0].items()


def test_no_reason_says_free_of(client: TestClient) -> None:
    headers = profile(
        client,
        avoid=["palm-oil", "peanuts", "milk-and-dairy"],
        prefer=["millets"],
        nutritionGoals=["low-sugar", "low-sodium", "low-sat-fat", "high-protein", "high-fibre"],
    )
    body = recommended(client, headers)
    texts = [r["text"] for p in body["items"] for r in p["recommendation"]["reasons"]]
    assert texts and not [t for t in texts if "free" in t.lower()]


# --- 6.3 recommended order in a search ----------------------------------------


def test_no_profile_or_no_preferences(client: TestClient) -> None:
    res = client.get(f"{API}/products", params={"order": "recommended"})
    assert res.status_code == 409 and res.json()["code"] == "preferences-required"
    res = client.get(f"{API}/products", params={"order": "recommended"}, headers=profile(client))
    assert res.status_code == 409
    # A wrong token is a 401, so the client can forget it.
    bad = {"Authorization": "Bearer 00000000-0000-0000-0000-000000000000.nope"}
    assert client.get(f"{API}/products", params={"order": "recommended"}, headers=bad).status_code == 401
    # Searching by name order needs no profile and is unchanged.
    assert client.get(f"{API}/products").status_code == 200


def test_recommended_order_respects_search_filters(client: TestClient) -> None:
    body = recommended(client, profile(client, nutritionGoals=["low-sugar"]), **{"in": "added-sugars"})
    for p in body["items"]:
        assert "added-sugars" in p["composition"]
    scores = [p["recommendation"]["score"] for p in body["items"]]
    assert scores == sorted(scores, reverse=True)


def test_left_out_count(client: TestClient) -> None:
    headers = profile(client, diet="vegetarian", avoid=["peanuts"])
    body = recommended(client, headers)
    everything = client.get(f"{API}/products", params={"limit": 100}).json()["total"]
    # Left out: kokum (partial), peanut cookie, trace biscuit, egg biscuit.
    assert (body["total"], body["leftOut"]) == (everything - 4, 4)
    filtered = recommended(client, headers, ex="palm-oil")
    assert filtered["leftOut"] == 4 and filtered["total"] == everything - 5  # plain biscuit is filtered out


# --- 6.4 alternatives and fit -------------------------------------------------


def alternatives(client: TestClient, product_id: str, headers: dict[str, str]) -> dict[str, Any]:
    res = client.get(f"{API}/products/{product_id}/alternatives", headers=headers)
    assert res.status_code == 200, res.text
    assert res.headers["cache-control"] == "private, no-store"
    return res.json()


def test_alternatives_are_eligible_same_category_and_score_higher(client: TestClient) -> None:
    headers = profile(client, avoid=["peanuts"], nutritionGoals=["low-sugar"])
    body = alternatives(client, OAT, headers)  # eligible, score 0
    assert body["viewedEligible"] is True and body["viewedScore"] == 0
    ids = [p["id"] for p in body["items"]]
    assert ids and len(ids) <= 5
    assert NAMKEEN not in ids and OAT not in ids and TRACE not in ids and PEANUT not in ids
    assert all(p["category"] == "Biscuits" for p in body["items"])
    assert all(p["recommendation"]["score"] > 0 for p in body["items"])
    scores = [p["recommendation"]["score"] for p in body["items"]]
    assert scores == sorted(scores, reverse=True)


def test_comparison_reason_uses_both_values(client: TestClient) -> None:
    body = alternatives(client, PLAIN, profile(client, nutritionGoals=["low-sugar"]))
    ragi = next(p for p in body["items"] if p["id"] == RAGI)
    sugar = next(r for r in ragi["recommendation"]["reasons"] if r.get("goal") == "low-sugar")
    assert (sugar["value"], sugar["otherValue"]) == (3, 30)
    assert sugar["text"] == "Less sugar: 3 g vs 30 g per 100 g"


def test_alternatives_for_a_product_that_breaks_a_rule(client: TestClient) -> None:
    body = alternatives(client, PEANUT, profile(client, avoid=["peanuts"]))
    assert body["viewedEligible"] is False and body["viewedScore"] is None
    assert body["items"]  # any eligible biscuit is a better choice
    texts = [r["text"] for p in body["items"] for r in p["recommendation"]["reasons"]]
    assert not [t for t in texts if "free" in t.lower()]


def test_no_alternatives(client: TestClient) -> None:
    body = alternatives(client, RAGI, profile(client, prefer=["millets"], nutritionGoals=["low-sugar"]))
    assert body["items"] == []
    assert (
        client.get(f"{API}/products/{NAMKEEN}/alternatives", headers=profile(client, prefer=["rice"])).json()["items"]
        == []
    )


def test_alternatives_need_preferences(client: TestClient) -> None:
    assert client.get(f"{API}/products/{OAT}/alternatives").status_code == 409
    assert client.get(f"{API}/products/off-0/alternatives", headers=profile(client, prefer=["oats"])).status_code == 404


def test_fit_on_detail_and_broken_rule_wording(client: TestClient) -> None:
    headers = profile(client, diet="vegetarian", avoid=["peanuts"])
    res = client.get(f"{API}/products/{TRACE}", headers=headers)
    assert res.headers["cache-control"] == "private, no-store"
    fit = res.json()["fit"]
    assert fit["eligible"] is False
    assert fit["brokenRules"] == [{"kind": "avoid-trace", "text": "May contain peanuts", "termId": "peanuts"}]
    egg = client.get(f"{API}/products/{EGG}", headers=headers).json()["fit"]
    assert egg["brokenRules"][0]["text"] == "Not vegetarian: its label lists an ingredient your diet rules out"
    kokum = client.get(f"{API}/products/{KOKUM}", headers=headers).json()["fit"]
    assert [r["kind"] for r in kokum["brokenRules"]] == ["label", "diet"]
    peanut = client.get(f"{API}/products/{PEANUT}", headers=headers).json()["fit"]
    assert peanut["brokenRules"][0]["text"] == "Lists peanuts, which you avoid"
    assert client.get(f"{API}/products/{RAGI}", headers=headers).json()["fit"] == {"eligible": True, "brokenRules": []}
    # No token: no fit, and the response may be cached as before.
    plain = client.get(f"{API}/products/{RAGI}")
    assert plain.json()["fit"] is None and plain.headers.get("cache-control") != "private, no-store"


# --- 6.5 explicit input only --------------------------------------------------


def test_browsing_does_not_change_recommendations(client: TestClient) -> None:
    headers = profile(client, prefer=["millets"], avoid=["peanuts"], nutritionGoals=["low-sugar"])
    before = recommended(client, headers)
    alt_before = alternatives(client, PLAIN, headers)
    for product_id in (PLAIN, OAT, EGG, TRACE, RAGI, PEANUT, KOKUM, NAMKEEN, PLAIN, PLAIN):
        assert client.get(f"{API}/products/{product_id}", headers=headers).status_code == 200
    for params in ({"in": "sugar"}, {"ex": "palm-oil"}, {"ex": "peanuts", "complete": 1}):
        assert client.get(f"{API}/products", params=params, headers=headers).status_code == 200
    assert recommended(client, headers) == before
    assert alternatives(client, PLAIN, headers) == alt_before


def test_forty_matches_fifteen_left_out(clean_db: Engine, api_db: Engine, tmp_path: Path) -> None:
    """recommendations spec: a search matching 40 products, 15 of which break a hard rule."""
    rows = [biscuit(f"89100000{i:05d}", f"Rice Cracker {i:02d}", ["Rice", "Salt"]) for i in range(25)]
    rows += [biscuit(f"89200000{i:05d}", f"Peanut Cracker {i}", ["Peanuts", "Salt"]) for i in range(5)]
    rows += [
        biscuit(f"89300000{i:05d}", f"Trace Cracker {i}", ["Rice", "Salt"], traces_tags=["en:peanuts"])
        for i in range(5)
    ]
    rows += [biscuit(f"89400000{i:05d}", f"Egg Cracker {i}", ["Rice", "Egg", "Salt"]) for i in range(5)]
    rows += [biscuit(f"89500000{i:05d}", f"Oat Bar {i}", ["Oats"]) for i in range(3)]  # not matched by in=salt
    directory = write_snapshot(tmp_path / "2026-12-01", rows)
    load_build(clean_db, build_snapshot(directory, VOCABULARY, VOCAB_JSON, overrides_dir=tmp_path / "none"))
    with TestClient(create_app(api_db), raise_server_exceptions=False) as c:
        headers = profile(c, diet="vegetarian", avoid=["peanuts"])
        assert c.get(f"{API}/products", params={"in": "salt"}).json()["total"] == 40
        body = recommended(c, headers, **{"in": "salt", "limit": 10})
        assert (body["total"], body["leftOut"], len(body["items"]), body["nextOffset"]) == (25, 15, 10, 10)
        assert all(p["name"].startswith("Rice Cracker") for p in body["items"])
