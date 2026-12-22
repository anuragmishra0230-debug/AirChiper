import asyncio
from collections import OrderedDict, deque
from contextlib import asynccontextmanager
import os
import secrets
import time
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import (
    Body,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request as HttpRequest,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from . import community, db, archive, views
from .contracts import Report, Session
from .models import Model, Place, Request, Scenario, Controls
from .providers import collector
from .report import report
from .tutorial import PRESETS, scenario, simulate

sessions = OrderedDict()
active = OrderedDict()
saved = {}
reports = OrderedDict()
locks = [asyncio.Lock() for _ in range(16)]


def prune():
    for key in list(sessions):
        if sessions[key]["expires"] < time.monotonic():
            sessions.pop(key)
    for key in list(active):
        if active[key][1] < time.monotonic():
            active.pop(key)
            saved.pop(key, None)


async def live(p):
    p = Place(lat=round(p.lat, 1), lon=round(p.lon, 1))
    reg = db.region(p)
    active[reg] = (p, time.monotonic() + 1800)
    active.move_to_end(reg)
    if len(active) > 32:
        key, _ = active.popitem(last=False)
        saved.pop(key, None)
    async with locks[hash(reg) % len(locks)]:
        ds = await collector.collect(p)
        sig = tuple((h.status, h.retrieved_at) for h in ds.providers)
        if saved.get(reg) != sig:
            await run_in_threadpool(db.persist, ds)
            saved[reg] = sig
        return ds


async def tick():
    prune()
    for p, expiry in list(active.values()):
        if expiry > time.monotonic():
            await live(p)
            active[db.region(p)] = (p, expiry)


@asynccontextmanager
async def lifespan(app):
    scheduler = AsyncIOScheduler()
    scheduler.add_job(tick, "interval", seconds=90, max_instances=1, coalesce=True)
    scheduler.start()
    yield
    scheduler.shutdown(wait=False)


app = FastAPI(title="AeroCipher AI", version="1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)
windows = OrderedDict()


@app.middleware("http")
async def limits(req: HttpRequest, call_next):
    host = req.client.host if req.client else "local"
    t = time.monotonic()
    window = windows.setdefault(host, deque())
    windows.move_to_end(host)
    if len(windows) > 4096:
        windows.popitem(last=False)
    while window and t - window[0] > 60:
        window.popleft()
    if len(window) >= 150:
        return JSONResponse(
            {"detail": "Request rate limit"}, 429, headers={"Retry-After": "60"}
        )
    window.append(t)
    if req.method == "POST":
        size = 0
        body = bytearray()
        async for part in req.stream():
            size += len(part)
            if size > 32768:
                return JSONResponse({"detail": "Request exceeds 32 KiB"}, 413)
            body.extend(part)
        req._body = bytes(body) if size else b""
    return await call_next(req)


@app.exception_handler(Exception)
async def failure(req, exc):
    import logging

    logging.getLogger("aerocipher").error("Request failed: %s", type(exc).__name__)
    return JSONResponse({"detail": "Service temporarily unavailable"}, 503)


def state(key):
    prune()
    if key not in sessions:
        raise HTTPException(404, "Tutorial session expired")
    sessions[key]["expires"] = time.monotonic() + 7200
    return sessions[key]


def credential(authorization: str | None = Header(default=None)):
    return (
        authorization.removeprefix("Bearer ")
        if authorization and authorization.startswith("Bearer ")
        else ""
    )


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "AeroCipher AI"}


@app.get("/api/tutorial/scenarios")
def scenarios() -> dict[str, dict]:
    return {k: dict(title=v[0], settings=scenario(k)) for k, v in PRESETS.items()}


@app.post("/api/tutorial/session", response_model=Session)
async def new_session(s: Scenario = Body(default=Scenario())):
    prune()
    if len(sessions) >= 128:
        raise HTTPException(429, "Tutorial session capacity reached")
    key = secrets.token_urlsafe(32)
    sessions[key] = dict(
        settings=s,
        dataset=simulate(s),
        expires=time.monotonic() + 7200,
        missions={},
        version=0,
    )
    return dict(session=key, scenario=s)


class Edit(Model):
    session: str
    scenario: Scenario


@app.post("/api/tutorial/simulate", response_model=Session)
async def edit(e: Edit):
    st = state(e.session)
    st.pop("replay_at", None)
    st.update(
        settings=e.scenario, dataset=simulate(e.scenario), version=st["version"] + 1
    )
    return dict(session=e.session, scenario=e.scenario)


class Key(Model):
    session: str


@app.post("/api/tutorial/reset", response_model=Session)
async def reset(e: Key):
    st = state(e.session)
    st["missions"].clear()
    return await edit(Edit(session=e.session, scenario=scenario(st["settings"].preset)))


@app.post("/api/tutorial/exit")
async def leave(e: Key) -> dict[str, bool]:
    sessions.pop(e.session, None)
    return {"closed": True}


async def analyze(q):
    if q.session:
        st = state(q.session)
        ds = st["dataset"]
        version = (q.session, st["version"])
    else:
        ds = await live(q.place)
        ages = frozenset(
            (
                r.source,
                r.station,
                r.observed_at,
                (ds.at - r.observed_at).total_seconds() <= 3600,
                (ds.at - r.observed_at).total_seconds() <= 10800,
            )
            for r in ds.readings
            if r.observed_at
            and r.pollutant == "pm25"
            and abs((ds.at - r.observed_at).total_seconds()) < 14400
        )
        version = (
            db.region(ds.place),
            int(ds.at.timestamp() / 3600),
            ages,
            tuple((h.status, h.retrieved_at) for h in ds.providers),
        )
    key = (version, q.controls.model_dump_json())
    if key not in reports:
        obj = await run_in_threadpool(report, ds, q.controls)
        obj["accuracy"] = (
            dict(
                n=0,
                mae=None,
                rmse=None,
                status="Live evaluations are isolated from simulation",
                calibration=None,
            )
            if q.session
            else await run_in_threadpool(db.accuracy, db.region(ds.place))
        )
        obj["replay_at"] = st.get("replay_at") if q.session else None
        metrics = obj["accuracy"]
        truth = obj["truth"]
        calibration = metrics.get("calibration")
        if metrics["mae"] is not None:
            truth["confidence"]["model"] = (
                f"Historical regional PM2.5 MAE {metrics['mae']:.1f} µg/m³ across {metrics['n']} matched hours"
            )
            if (
                calibration
                and calibration["improves"]
                and truth["regional"] is not None
            ):
                truth["calibrated_regional"] = max(
                    0, round(truth["regional"] - calibration["bias"], 2)
                )
                truth["confidence"]["model"] += (
                    f"; held-out bias correction improved MAE from {calibration['raw_mae']:.1f} to {calibration['adjusted_mae']:.1f} µg/m³"
                )
        if not q.session and q.controls == Controls():
            await run_in_threadpool(archive.persist_summary, ds, obj)
        reports[key] = obj
        if len(reports) > 128:
            reports.popitem(last=False)
    return reports[key]


@app.post("/api/analysis", response_model=Report)
async def analysis(q: Request):
    return await analyze(q)


@app.get("/api/location/overview", response_model=Report)
async def overview(place: Place = Depends()):
    return await analyze(Request(place=place))


views.register(app, analyze)
from .hysplit import Job, jobs


@app.get("/api/trajectory/jobs", response_model=list[Job])
def trajectory_jobs():
    return jobs()


@app.get("/api/trajectory/jobs/{job_id}", response_model=Job)
def trajectory_status(job_id: str):
    for job in jobs():
        if job.id == job_id:
            return job
    raise HTTPException(404, "Job unavailable")


@app.get("/api/archive")
def archive_index(place: Place = Depends()) -> list[dict[str, str]]:
    return archive.list_snapshots(place)


class Replay(Key):
    snapshot: str


@app.post("/api/tutorial/replay", response_model=Session)
async def replay(e: Replay):
    st = state(e.session)
    ds = archive.restore(e.snapshot)
    if not ds:
        raise HTTPException(404, "Archive snapshot unavailable")
    preset = Scenario(lat=ds.place.lat, lon=ds.place.lon, at=ds.at)
    st.update(
        dataset=ds,
        settings=preset,
        replay_at=ds.at,
        version=st["version"] + 1,
        missions={},
    )
    return dict(session=e.session, scenario=preset, replay_at=ds.at)


class Publish(Request):
    mission_key: str


@app.post("/api/community/accounts")
def register() -> dict[str, str]:
    return {"token": community.volunteer()}


@app.post("/api/community/missions")
async def list_missions(q: Request) -> list[dict]:
    if q.session:
        return list(state(q.session)["missions"].values())
    return community.listed(
        db.region(Place(lat=round(q.place.lat, 1), lon=round(q.place.lon, 1)))
    )


@app.post("/api/community/publish")
async def publish(q: Publish, token: str = Depends(credential)) -> dict[str, str]:
    obj = await analyze(q)
    m = next((m for m in obj["missions"] if m["key"] == q.mission_key), None)
    if not m:
        raise HTTPException(422, "Evidence does not support this mission")
    if q.session:
        st = state(q.session)
        mid = m["key"]
        st["missions"].setdefault(
            mid,
            dict(
                id=mid,
                title=m["title"],
                status="planned",
                participants=0,
                outcomes=[],
                evidence=m,
            ),
        )
    else:
        mid = community.publish(db.region(obj["place"]), m, token)
    return {"id": mid}


@app.post("/api/community/activity")
async def activity(
    op: community.Activity, token: str = Depends(credential)
) -> dict[str, bool]:
    if op.session:
        m = state(op.session)["missions"].get(op.mission)
        if not m:
            raise HTTPException(404, "Simulated mission unavailable")
        if op.action == "join":
            m["participants"] = 1
        elif op.action == "submit":
            if not op.description.strip() or not op.reference.strip():
                raise HTTPException(422, "Add an operational record and a reference")
            m["outcomes"] = [
                dict(
                    id="sample",
                    description=op.description,
                    reference=op.reference,
                    status="pending",
                )
            ]
        elif m["outcomes"] and m["outcomes"][0]["id"] == op.outcome:
            m["outcomes"][0]["status"] = "verified"
            m["status"] = "completed"
        else:
            raise HTTPException(409, "Submit an operational record first")
    else:
        await run_in_threadpool(community.change, op, token)
    return {"saved": True}
