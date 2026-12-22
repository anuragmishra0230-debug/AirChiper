import asyncio
from datetime import timedelta
import httpx
import pytest
from backend.app import providers
from backend.app.models import Place, now


def test_air_adapter_preserves_grid_units_and_valid_time():
    def handler(req):
        assert req.url.params["domains"] == "cams_global"
        fields = providers.NAMES
        return httpx.Response(
            200,
            json={
                "latitude": 28.8,
                "longitude": 77.2,
                "hourly_units": {k: "µg/m³" for k in fields},
                "hourly": {"time": ["2025-11-12T12:00"], **{k: [12] for k in fields}},
            },
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            p = await providers.meteo(c, Place(lat=28.6, lon=77.2), True)
            assert p["grid"].lat == 28.8 and list(p["hours"].values())[0]["pm25"] == 12
            assert next(iter(p["hours"])).utcoffset() == timedelta(0)

    asyncio.run(run())


def test_openaq_hours_preferred_and_owner_preserved(monkeypatch):
    monkeypatch.setenv("OPENAQ_API_KEY", "fixture")
    at = now().replace(minute=0, second=0, microsecond=0)
    start = at - timedelta(hours=1)

    def handler(req):
        assert req.headers["X-API-Key"] == "fixture"
        if req.url.path == "/v3/locations":
            rows = [
                dict(
                    id=1,
                    name="Site A",
                    owner={"name": "Agency A"},
                    coordinates={"latitude": 28.6, "longitude": 77.2},
                    sensors=[dict(id=2, parameter=dict(name="pm25", units="µg/m³"))],
                )
            ]
        elif req.url.path.endswith("/latest"):
            rows = [dict(sensorsId=2, value=32, datetime={"utc": at.isoformat()})]
        elif req.url.path.endswith("/hours"):
            rows = [
                dict(
                    value=30,
                    coverage={"percentCoverage": 100},
                    period={
                        "datetimeFrom": {"utc": start.isoformat()},
                        "datetimeTo": {"utc": at.isoformat()},
                    },
                )
            ]
        else:
            raise AssertionError(req.url.path)
        return httpx.Response(200, json={"results": rows})

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            rows = (await providers.openaq(c, Place(lat=28.6, lon=77.2)))["readings"]
            assert (
                len(rows) == 1
                and rows[0].minutes == 60
                and rows[0].operator == "Agency A"
            )

    asyncio.run(run())


def test_cpcb_ambiguous_fields_and_firms_acquisition(monkeypatch):
    monkeypatch.setenv("CPCB_API_KEY", "fixture")
    monkeypatch.setenv("FIRMS_MAP_KEY", "fixture")

    def handler(req):
        if "firms" in req.url.host:
            return httpx.Response(
                200,
                text="latitude,longitude,acq_date,acq_time,instrument,satellite,confidence\n28.6,77.2,2025-11-12,0445,VIIRS,N,n\n",
            )
        return httpx.Response(
            200,
            json={
                "records": [
                    {
                        "station": "A",
                        "pollutant_id": "PM2.5",
                        "pollutant_avg": "50",
                        "last_update": "12-11-2025 16:30:00",
                        "latitude": "28.6",
                        "longitude": "77.2",
                    }
                ],
                "total": 1,
            },
        )

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            p = Place(lat=28.6, lon=77.2)
            r = (await providers.cpcb(c, p))["readings"][0]
            f = (await providers.firms(c, p))["fires"][0]
            assert (
                r.unit == "unknown"
                and r.minutes is None
                and r.observed_at is None
                and r.reported_at.hour == 11
            )
            assert (
                f.acquired_at.hour == 4
                and f.acquired_at.minute == 45
                and f.sensor == "VIIRS N"
            )

    asyncio.run(run())


def test_retry_after(monkeypatch):
    async def run():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(429, headers={"Retry-After": "120"})
            )
        ) as c:
            with pytest.raises(providers.Cooldown) as exc:
                await providers.get(c, "https://example.invalid")
            assert exc.value.args == (120,)

    asyncio.run(run())
