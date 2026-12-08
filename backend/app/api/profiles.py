"""Anonymous preference profiles.

A profile is created without any personal details. Its token, ``<profile-uuid>.<secret>``, is returned
once, at creation; the server keeps only a SHA-256 hash of the secret (the secret is 256 random bits,
so a slow password hash adds nothing). Every other call needs ``Authorization: Bearer <token>``.
A missing profile and a wrong secret get the same 401, so ids cannot be probed.

Only what the user enters is stored. No route here (or elsewhere) records browsing.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field
from sqlalchemy import Connection, delete, func, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.api.deps import Conn
from app.api.errors import ApiError
from app.api.schemas import Model
from app.db import tables as t
from app.recommend.profile import RecProfile

router = APIRouter()

Diet = Literal["none", "vegetarian", "eggetarian", "vegan", "jain"]
Goal = Literal["low-sugar", "low-sodium", "low-sat-fat", "high-protein", "high-fibre"]
TERM_LISTS = ("avoid", "limit", "prefer")


class Preferences(Model):
    diet: Diet | None = None
    avoid: list[str] = Field(default_factory=list, description="Term ids to avoid strictly, e.g. allergens")
    limit: list[str] = Field(default_factory=list, description="Term ids to have less of")
    prefer: list[str] = Field(default_factory=list, description="Term ids to have more of")
    nutrition_goals: list[Goal] = Field(default_factory=list)


class CreatedProfile(Model):
    id: uuid.UUID
    token: str
    """Shown only once. Send it as `Authorization: Bearer <token>`."""
    preferences: Preferences


class ProfileResponse(Model):
    id: uuid.UUID
    preferences: Preferences
    created_at: datetime
    updated_at: datetime


def _hash(secret: str) -> bytes:
    return hashlib.sha256(secret.encode()).digest()


_UNAUTHORIZED = ApiError(401, "unauthorized", "A valid profile token is required.")
_bearer = HTTPBearer(auto_error=False)


def current_profile(
    conn: Conn, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> uuid.UUID:
    if credentials is None:
        raise _UNAUTHORIZED
    profile_part, _, secret = credentials.credentials.partition(".")
    try:
        profile_id = uuid.UUID(profile_part)
    except ValueError:
        raise _UNAUTHORIZED from None
    stored = conn.execute(select(t.profile.c.token_hash).where(t.profile.c.id == profile_id)).scalar_one_or_none()
    # Compare even when the profile is missing, so both cases take the same path.
    expected = stored if stored is not None else b"\0" * 32
    if not secret or not hmac.compare_digest(_hash(secret), bytes(expected)) or stored is None:
        raise _UNAUTHORIZED
    return profile_id


ProfileId = Annotated[uuid.UUID, Depends(current_profile)]


def optional_profile(
    conn: Conn, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> uuid.UUID | None:
    """No token: None. A token that is wrong or whose profile is gone: 401, so the client can forget it."""
    return None if credentials is None else current_profile(conn, credentials)


OptionalProfileId = Annotated[uuid.UUID | None, Depends(optional_profile)]


def rec_profile(conn: Connection, profile_id: uuid.UUID | None) -> RecProfile | None:
    if profile_id is None:
        return None
    p = _read(conn, profile_id).preferences
    return RecProfile.from_preferences(p.diet, p.avoid, p.limit, p.prefer, list(p.nutrition_goals))


@router.post("/profiles", status_code=201, response_model=CreatedProfile, summary="Create an anonymous profile")
def create_profile(conn: Conn) -> CreatedProfile:
    profile_id = uuid.uuid4()
    secret = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    conn.execute(insert(t.profile).values(id=profile_id, token_hash=_hash(secret)))
    conn.execute(insert(t.profile_preference).values(profile_id=profile_id))
    conn.commit()
    return CreatedProfile(id=profile_id, token=f"{profile_id}.{secret}", preferences=Preferences())


@router.get("/profiles/me", response_model=ProfileResponse, summary="Read your profile")
def read_profile(conn: Conn, profile_id: ProfileId) -> ProfileResponse:
    return _read(conn, profile_id)


@router.put("/profiles/me", response_model=ProfileResponse, summary="Replace all your preferences")
def replace_preferences(conn: Conn, profile_id: ProfileId, preferences: Preferences) -> ProfileResponse:
    lists = {name: list(dict.fromkeys(getattr(preferences, name))) for name in TERM_LISTS}
    _check_terms(conn, lists)
    goals = list(dict.fromkeys(preferences.nutrition_goals))
    # One transaction (begun by the token check): all of it is saved, or none of it.
    conn.execute(update(t.profile).where(t.profile.c.id == profile_id).values(updated_at=func.now()))
    stmt = pg_insert(t.profile_preference).values(profile_id=profile_id, diet=preferences.diet, nutrition_goals=goals)
    conn.execute(
        stmt.on_conflict_do_update(
            index_elements=[t.profile_preference.c.profile_id],
            set_={"diet": stmt.excluded.diet, "nutrition_goals": stmt.excluded.nutrition_goals},
        )
    )
    conn.execute(delete(t.profile_term).where(t.profile_term.c.profile_id == profile_id))
    rows = [
        {"profile_id": profile_id, "term_id": term_id, "list": name, "position": i}
        for name, ids in lists.items()
        for i, term_id in enumerate(ids)
    ]
    if rows:
        conn.execute(insert(t.profile_term), rows)
    conn.commit()
    return _read(conn, profile_id)


@router.delete("/profiles/me", status_code=204, summary="Delete your profile and all its preferences")
def delete_profile(conn: Conn, profile_id: ProfileId) -> Response:
    conn.execute(delete(t.profile).where(t.profile.c.id == profile_id))
    conn.commit()
    return Response(status_code=204)


def _check_terms(conn: Connection, lists: dict[str, list[str]]) -> None:
    owner: dict[str, str] = {}
    for name, ids in lists.items():
        for term_id in ids:
            if term_id in owner:
                raise ApiError(
                    422,
                    "term-in-two-lists",
                    f'"{term_id}" is in both {owner[term_id]} and {name}; a term can be in only one list.',
                    [{"parameter": name, "message": f'"{term_id}" is already in {owner[term_id]}'}],
                )
            owner[term_id] = name
    if not owner:
        return
    known = set(conn.execute(select(t.term.c.id).where(t.term.c.id.in_(list(owner)))).scalars())
    unknown = [term_id for term_id in owner if term_id not in known]
    if unknown:
        raise ApiError(
            422,
            "unknown-term",
            "Unknown ingredient or group: " + ", ".join(f'"{u}"' for u in unknown),
            [{"parameter": owner[u], "message": f'"{u}" is not in the vocabulary'} for u in unknown],
        )


def _read(conn: Connection, profile_id: uuid.UUID) -> ProfileResponse:
    p = conn.execute(select(t.profile).where(t.profile.c.id == profile_id)).mappings().one()
    pref = (
        conn.execute(select(t.profile_preference).where(t.profile_preference.c.profile_id == profile_id))
        .mappings()
        .first()
    )
    lists: dict[str, list[str]] = {name: [] for name in TERM_LISTS}
    # Terms retired from the vocabulary by a catalog reload are skipped, not shown.
    known = select(t.term.c.id)
    for term_id, name in conn.execute(
        select(t.profile_term.c.term_id, t.profile_term.c.list)
        .where(t.profile_term.c.profile_id == profile_id, t.profile_term.c.term_id.in_(known))
        .order_by(t.profile_term.c.list, t.profile_term.c.position)
    ):
        lists[name].append(term_id)
    return ProfileResponse(
        id=profile_id,
        created_at=p["created_at"],
        updated_at=p["updated_at"],
        preferences=Preferences(
            diet=pref["diet"] if pref else None,
            nutrition_goals=list(pref["nutrition_goals"]) if pref else [],
            **lists,
        ),
    )
