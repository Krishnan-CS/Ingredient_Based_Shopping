"""Anonymous preference profiles: creation, token access, validation, replacement, deletion, privacy."""

from __future__ import annotations

import logging
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

API = "/api/v1"


def create(client: TestClient) -> dict[str, Any]:
    res = client.post(f"{API}/profiles")
    assert res.status_code == 201
    return res.json()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def stored_rows(engine: Engine, profile_id: str) -> list[Any]:
    with engine.connect() as conn:
        return [
            list(conn.execute(text("SELECT * FROM userdata.profile WHERE id = :p"), {"p": profile_id})),
            list(
                conn.execute(text("SELECT * FROM userdata.profile_preference WHERE profile_id = :p"), {"p": profile_id})
            ),
            list(
                conn.execute(
                    text("SELECT * FROM userdata.profile_term WHERE profile_id = :p ORDER BY term_id"),
                    {"p": profile_id},
                )
            ),
        ]


VALID = {
    "diet": "vegetarian",
    "avoid": ["peanuts"],
    "prefer": ["millets"],
    "limit": [],
    "nutritionGoals": ["low-sugar"],
}

# --- 6.1 creation --------------------------------------------------------


def test_create_profile(client: TestClient) -> None:
    body = create(client)
    uuid.UUID(body["id"])
    assert body["token"].startswith(body["id"] + ".")
    assert body["preferences"] == {"diet": None, "avoid": [], "limit": [], "prefer": [], "nutritionGoals": []}


def test_token_is_not_stored_in_plain_form(client: TestClient, sample_db: Engine) -> None:
    body = create(client)
    secret = body["token"].split(".", 1)[1]
    with sample_db.connect() as conn:
        dump = " ".join(
            str(r) for r in conn.execute(text("SELECT id::text, encode(token_hash, 'escape') FROM userdata.profile"))
        )
        hex_dump = " ".join(
            conn.execute(text("SELECT encode(token_hash, 'hex') FROM userdata.profile")).scalars().all()
        )
    assert secret not in dump
    assert body["token"] not in dump
    assert secret.encode().hex() not in hex_dump
    # Only a 32-byte hash is kept.
    assert len(bytes.fromhex(hex_dump.split()[0])) == 32


def test_token_returned_only_at_creation(client: TestClient) -> None:
    body = create(client)
    res = client.get(f"{API}/profiles/me", headers=auth(body["token"]))
    assert "token" not in res.json()


# --- 6.2 token access ----------------------------------------------------


def test_correct_token(client: TestClient) -> None:
    body = create(client)
    res = client.get(f"{API}/profiles/me", headers=auth(body["token"]))
    assert res.status_code == 200
    assert res.json()["id"] == body["id"]


def test_missing_token(client: TestClient) -> None:
    res = client.get(f"{API}/profiles/me")
    assert res.status_code == 401
    assert res.headers["www-authenticate"] == "Bearer"
    assert res.headers["content-type"].startswith("application/problem+json")


def test_token_of_another_profile(client: TestClient) -> None:
    a, b = create(client), create(client)
    forged = a["id"] + "." + b["token"].split(".", 1)[1]
    res = client.get(f"{API}/profiles/me", headers=auth(forged))
    assert res.status_code == 401


def test_unknown_profile_same_as_wrong_token(client: TestClient) -> None:
    a = create(client)
    wrong_secret = client.get(f"{API}/profiles/me", headers=auth(a["id"] + ".nope"))
    unknown = client.get(f"{API}/profiles/me", headers=auth(f"{uuid.uuid4()}." + a["token"].split(".", 1)[1]))
    garbage = client.get(f"{API}/profiles/me", headers=auth("not-a-token"))
    assert wrong_secret.status_code == unknown.status_code == garbage.status_code == 401
    assert wrong_secret.json() == unknown.json() == garbage.json()


# --- 6.3 read and replace ------------------------------------------------


def test_save_and_read_preferences(client: TestClient) -> None:
    body = create(client)
    res = client.put(f"{API}/profiles/me", headers=auth(body["token"]), json=VALID)
    assert res.status_code == 200
    read = client.get(f"{API}/profiles/me", headers=auth(body["token"])).json()
    assert read["preferences"] == VALID


def test_whole_profile_is_replaced(client: TestClient) -> None:
    body = create(client)
    h = auth(body["token"])
    client.put(f"{API}/profiles/me", headers=h, json={**VALID, "prefer": ["oats"]})
    client.put(f"{API}/profiles/me", headers=h, json={"prefer": ["millets"]})
    prefs = client.get(f"{API}/profiles/me", headers=h).json()["preferences"]
    assert prefs == {"diet": None, "avoid": [], "limit": [], "prefer": ["millets"], "nutritionGoals": []}


def test_update_records_time(client: TestClient) -> None:
    body = create(client)
    h = auth(body["token"])
    before = client.get(f"{API}/profiles/me", headers=h).json()["updatedAt"]
    after = client.put(f"{API}/profiles/me", headers=h, json=VALID).json()["updatedAt"]
    assert after > before


@pytest.mark.parametrize(
    ("payload", "status", "fragment"),
    [
        ({"avoid": ["unobtainium"]}, 422, "unobtainium"),
        ({"avoid": ["sugar"], "prefer": ["sugar"]}, 422, "sugar"),
        ({"diet": "carnivore"}, 422, "vegetarian"),
        ({"nutritionGoals": ["more-cake"]}, 422, "low-sugar"),
    ],
    ids=["unknown term", "term in two lists", "unknown diet", "unknown goal"],
)
def test_rejected_update_changes_nothing(
    client: TestClient, sample_db: Engine, payload: dict[str, Any], status: int, fragment: str
) -> None:
    body = create(client)
    h = auth(body["token"])
    client.put(f"{API}/profiles/me", headers=h, json=VALID)
    before = stored_rows(sample_db, body["id"])
    res = client.put(f"{API}/profiles/me", headers=h, json=payload)
    assert res.status_code == status
    assert fragment in res.text
    assert stored_rows(sample_db, body["id"]) == before


def test_retired_term_is_skipped_on_read(client: TestClient, sample_db: Engine) -> None:
    body = create(client)
    h = auth(body["token"])
    client.put(f"{API}/profiles/me", headers=h, json={"avoid": ["palm-oil", "sugar"]})
    with sample_db.begin() as conn:  # simulate a term that a later vocabulary no longer has
        conn.execute(text("UPDATE userdata.profile_term SET term_id = 'retired-term' WHERE term_id = 'sugar'"))
    assert client.get(f"{API}/profiles/me", headers=h).json()["preferences"]["avoid"] == ["palm-oil"]


# --- 6.4 deletion --------------------------------------------------------


def test_delete_profile(client: TestClient, sample_db: Engine) -> None:
    body = create(client)
    h = auth(body["token"])
    client.put(f"{API}/profiles/me", headers=h, json=VALID)
    assert client.delete(f"{API}/profiles/me", headers=h).status_code == 204
    assert client.get(f"{API}/profiles/me", headers=h).status_code == 401
    assert stored_rows(sample_db, body["id"]) == [[], [], []]


# --- 6.5 explicit input only, nothing logged -----------------------------


def test_browsing_is_not_recorded(client: TestClient, sample_db: Engine) -> None:
    body = create(client)
    h = auth(body["token"])
    client.put(f"{API}/profiles/me", headers=h, json=VALID)
    before = stored_rows(sample_db, body["id"])
    client.get(f"{API}/products", params={"ex": "palm-oil"}, headers=h)
    first = client.get(f"{API}/products", headers=h).json()["items"][0]["id"]
    client.get(f"{API}/products/{first}", headers=h)
    client.get(f"{API}/vocabulary", headers=h)
    assert stored_rows(sample_db, body["id"]) == before


def test_preferences_not_logged(client: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        body = create(client)
        h = auth(body["token"])
        client.put(f"{API}/profiles/me", headers=h, json={**VALID, "avoid": ["peanuts", "palm-oil"]})
        client.put(f"{API}/profiles/me", headers=h, json={"avoid": ["unobtainium"]})
        client.get(f"{API}/profiles/me", headers=h)
    logged = caplog.text
    for value in ("peanuts", "palm-oil", "millets", "vegetarian", "low-sugar", "unobtainium"):
        assert value not in logged
    assert body["token"].split(".", 1)[1] not in logged
