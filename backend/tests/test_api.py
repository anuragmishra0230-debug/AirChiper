import asyncio
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from backend.app import db, providers, community
from backend.app.main import app
from backend.app.models import Place
from backend.app.tutorial import scenario, simulate


def test_credentials_missing(monkeypatch):
    async def run():
        for name, env, fn in [
            ("CPCB", "CPCB_API_KEY", providers.cpcb),
            ("OpenAQ", "OPENAQ_API_KEY", providers.openaq),
            ("FIRMS", "FIRMS_MAP_KEY", providers.firms),
        ]:
            monkeypatch.delenv(env, raising=False)
            assert (await fn(None, Place(lat=0, lon=0)))["status"] == "needs key"

    asyncio.run(run())


def test_coalesced_polling_and_failure(monkeypatch):
    calls = []

    async def fake(c, p):
        calls.append(1)
        await asyncio.sleep(0.015)
        return dict(detail="real parser test")

    async def fail(c, p):
        raise ValueError("invalid payload")

    async def run():
        coll = providers.Collector()
        place = Place(lat=20, lon=70)
        monkeypatch.setitem(providers.ADAPTERS, "sample", (fake, 600))
        await asyncio.gather(*(coll.fetch("sample", place) for _ in range(5)))
        await coll.fetch("sample", place)
        assert len(calls) == 1
        monkeypatch.setitem(providers.ADAPTERS, "failure", (fail, 600))
        assert (await coll.fetch("failure", place))[1].status == "unavailable"

    asyncio.run(run())


def test_simulation_api_and_isolation(monkeypatch):
    async def forbidden(*args):
        raise AssertionError("Tutorial attempted network")

    monkeypatch.setattr(providers.collector, "collect", forbidden)
    with TestClient(app) as c:
        key = c.post("/api/tutorial/session", json={}).json()["session"]
        scope = {"session": key}
        r = c.post("/api/analysis", json=scope)
        assert r.status_code == 200, r.text
        assert r.json()["event"] and r.json()["mode"] == "tutorial"
        assert (
            c.post(
                "/api/analysis", json={**scope, "place": {"lat": 0, "lon": 0}}
            ).status_code
            == 422
        )
        assert (
            c.post(
                "/api/community/publish", json={**scope, "mission_key": "spike"}
            ).status_code
            == 200
        )
        op = {**scope, "mission": "spike", "action": "join"}
        for _ in range(2):
            assert c.post("/api/community/activity", json=op).status_code == 200
        assert (
            c.post("/api/community/missions", json=scope).json()[0]["participants"] == 1
        )
        c.post("/api/tutorial/reset", json=scope)
        assert not c.post("/api/community/missions", json=scope).json()
        c.post("/api/tutorial/exit", json=scope)
        assert c.post("/api/analysis", json=scope).status_code == 404
    with db.engine.connect() as con:
        for t in (db.measurements, db.missions, db.runs, db.joins, db.forecasts):
            assert con.scalar(select(func.count()).select_from(t)) == 0


def test_invalid_inputs_and_body_limit():
    with TestClient(app) as c:
        assert (
            c.post("/api/analysis", json={"place": {"lat": 100, "lon": 0}}).status_code
            == 422
        )
        assert c.post("/api/tutorial/session", json={"pm25": -1}).status_code == 422
        assert c.post("/api/tutorial/session", content=b"x" * 40000).status_code == 413


def test_roles_and_idempotent_participation(monkeypatch):
    from fastapi import HTTPException

    org = "a" * 36
    review = "b" * 36
    monkeypatch.setenv("ORGANIZER_TOKEN", org)
    monkeypatch.setenv("REVIEWER_TOKEN", review)
    volunteer = community.volunteer()
    with pytest.raises(HTTPException):
        community.publish("x", {"key": "a", "title": "Check"}, volunteer)
    mid = community.publish("x", {"key": "a", "title": "Check"}, org)
    op = community.Activity(mission=mid, action="join")
    community.change(op, volunteer)
    community.change(op, volunteer)
    assert community.listed("x")[0]["participants"] == 1
    sub = community.Activity(
        mission=mid,
        action="submit",
        reference="https://example.org/record",
        description="Documented collection",
    )
    community.change(sub, org)
    oid = community.listed("x")[0]["outcomes"][0]["id"]
    verify = community.Activity(mission=mid, action="verify", outcome=oid)
    with pytest.raises(HTTPException):
        community.change(verify, org)
    community.change(verify, review)
    assert community.listed("x")[0]["status"] == "completed"
    with pytest.raises(HTTPException):
        community.change(verify, review)


def test_tutorial_cannot_be_persisted():
    with pytest.raises(ValueError):
        db.persist(simulate(scenario("spike")))
