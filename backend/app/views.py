"""Read-only resource views over the same coordinated collection used by the UI."""

from fastapi import APIRouter, Depends
from .models import Health, Hour, Place, Request
from .contracts import AuditReading, Comparison, Cure, Event, Metrics, Transport, Truth

router = APIRouter(prefix="/api")


def register(app, analyze):
    async def live_report(p: Place = Depends()):
        return await analyze(Request(place=p))

    @router.get("/providers/status", response_model=list[Health])
    async def source_status(r=Depends(live_report)):
        return r["providers"]

    @router.get("/pollution/latest", response_model=Truth)
    async def latest(r=Depends(live_report)):
        return r["truth"]

    @router.get("/pollution/history", response_model=list[Hour])
    async def history(r=Depends(live_report)):
        return r["history"]

    @router.get("/pollution/stations", response_model=list[AuditReading])
    @router.get("/truth/sources", response_model=list[AuditReading])
    async def stations(r=Depends(live_report)):
        return r["truth"]["audit"]

    @router.get("/incidents", response_model=list[Event])
    async def incidents(r=Depends(live_report)):
        return [r["event"]] if r["event"] else []

    @router.get("/accuracy/report", response_model=Metrics)
    async def accuracy(pollutant: str = "pm25", r=Depends(live_report)):
        from . import db

        return db.accuracy(db.region(r["place"]), pollutant)

    @router.post("/truth/recalculate", response_model=Truth)
    async def truth(q: Request):
        return (await analyze(q))["truth"]

    @router.post("/rewind/analyze", response_model=Transport)
    async def rewind(q: Request):
        return (await analyze(q))["rewind"]

    @router.post("/shadow/analyze", response_model=Transport)
    async def shadow(q: Request):
        return (await analyze(q))["shadow"]

    @router.post("/parallel/match", response_model=Comparison)
    async def parallel(q: Request):
        return (await analyze(q))["parallel"]

    @router.post("/cure/optimize", response_model=Cure)
    async def cure(q: Request):
        return (await analyze(q))["cure"]

    app.include_router(router)
