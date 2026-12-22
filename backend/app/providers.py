"""Adapters return provider-native evidence. All external traffic stays server-side."""

import asyncio
import csv
import io
import os
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import httpx
from .models import Dataset, Fire, Health, Hour, Place, Reading, now
from .science import distance

NAMES = {
    "pm2_5": "pm25",
    "pm10": "pm10",
    "carbon_monoxide": "co",
    "nitrogen_dioxide": "no2",
    "sulphur_dioxide": "so2",
    "ozone": "o3",
}
WEATHER = {
    "wind_speed_10m": "speed",
    "wind_direction_10m": "direction",
    "temperature_2m": "temp",
    "relative_humidity_2m": "rh",
    "rain": "rain",
}
CITIES = {
    "Delhi": (28.61, 77.21),
    "Mumbai": (19.08, 72.88),
    "Bengaluru": (12.97, 77.59),
    "Chennai": (13.08, 80.27),
    "Kolkata": (22.57, 88.36),
    "Pune": (18.52, 73.86),
}


def utc(s):
    parsed = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (
        parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    ).astimezone(timezone.utc)


async def get(client, url, **kwargs):
    for attempt in range(3):
        try:
            resp = await client.get(url, **kwargs)
            if resp.status_code == 429:
                # Honour long server cooldowns through the collector cache.
                raw = resp.headers.get("Retry-After", "60")
                raise Cooldown(min(86400, max(60, int(raw) if raw.isdigit() else 300)))
            resp.raise_for_status()
            return resp
        except (
            httpx.TimeoutException,
            httpx.TransportError,
            httpx.HTTPStatusError,
        ) as exc:
            if (
                isinstance(exc, httpx.HTTPStatusError)
                and exc.response.status_code < 500
            ):
                raise
            if attempt == 2:
                raise
            await asyncio.sleep(0.35 * 2**attempt)


class Cooldown(Exception):
    pass


async def meteo(client, p, air):
    fields = NAMES if air else WEATHER
    params = dict(
        latitude=p.lat,
        longitude=p.lon,
        timezone="GMT",
        past_days=14,
        forecast_days=3,
        hourly=",".join(fields),
    )
    url = (
        "https://air-quality-api.open-meteo.com/v1/air-quality"
        if air
        else "https://api.open-meteo.com/v1/forecast"
    )
    if air:
        params["domains"] = "cams_global"
    else:
        params.update(wind_speed_unit="ms", models="gfs_global")
    data = (await get(client, url, params=params)).json()
    hourly = data["hourly"]
    units = data["hourly_units"]
    expected = {"speed": "m/s", "direction": "°", "temp": "°C", "rh": "%", "rain": "mm"}
    values = {}
    for i, s in enumerate(hourly["time"]):
        row = {}
        for field, key in fields.items():
            unit = units.get(field, "").replace("μ", "µ")
            if unit == ("µg/m³" if air else expected[key]):
                row[key] = hourly[field][i]
        values[utc(s)] = row
    return dict(
        hours=values,
        grid=Place(lat=data["latitude"], lon=data["longitude"]),
        detail=f"{len(values)} hourly valid times",
        model="CAMS Global" if air else "NOAA GFS Global",
        resolution="0.4° regional grid" if air else "Global weather model; 10 m wind",
    )


async def openaq(client, p):
    key = os.getenv("OPENAQ_API_KEY")
    if not key:
        return dict(
            status="needs key", detail="Set OPENAQ_API_KEY for monitoring stations"
        )
    base = "https://api.openaq.org/v3"
    headers = {"X-API-Key": key}

    async def query(path, params=None):
        return (await get(client, base + path, headers=headers, params=params)).json()[
            "results"
        ]

    locs = await query(
        "/locations", dict(coordinates=f"{p.lat},{p.lon}", radius=25000, limit=10)
    )
    rows = []
    for loc in sorted(locs, key=lambda l: l.get("distance") or 0)[:3]:
        if loc.get("isMobile") or not loc.get("coordinates"):
            continue
        coords = loc["coordinates"]
        at = now()
        sensors = {s["id"]: s for s in loc["sensors"]}

        def record(sensor, value, when, minutes):
            param = sensor["parameter"]
            return Reading(
                source="OpenAQ",
                station=loc["name"],
                origin=loc["name"],
                operator=(loc.get("owner") or {}).get("name"),
                origin_id=str(loc["id"]),
                lat=coords["latitude"],
                lon=coords["longitude"],
                pollutant=param["name"].lower(),
                value=value,
                unit=param.get("units") or "unknown",
                observed_at=utc(when),
                retrieved_at=at,
                minutes=minutes,
                record_id=f"{loc['id']}/{sensor['id']}",
            )

        for obs in await query(f"/locations/{loc['id']}/latest"):
            sensor = sensors.get(obs["sensorsId"])
            if sensor:
                rows.append(record(sensor, obs["value"], obs["datetime"]["utc"], None))
        for sensor in sensors.values():
            if sensor["parameter"]["name"].lower() not in (
                "pm25",
                "pm10",
                "no2",
                "so2",
                "o3",
                "co",
                "nh3",
                "pb",
            ):
                continue
            span = 14 if sensor["parameter"]["name"].lower() == "pm25" else 2
            for obs in await query(
                f"/sensors/{sensor['id']}/hours",
                {
                    "datetime_from": (at - timedelta(days=span)).isoformat(),
                    "datetime_to": at.isoformat(),
                    "limit": 1000,
                },
            ):
                period = obs["period"]
                end = period["datetimeTo"]["utc"]
                start = period["datetimeFrom"]["utc"]
                if obs.get("flagInfo", {}) and obs["flagInfo"].get("hasFlags"):
                    continue
                if ((obs.get("coverage") or {}).get("percentCoverage") or 0) < 75:
                    continue
                rows.append(
                    record(
                        sensor,
                        obs["value"],
                        end,
                        round((utc(end) - utc(start)).total_seconds() / 60),
                    )
                )
    # Use hourly aggregates for analysis; keep native latest where aggregates are missing.
    hourly = {(r.station, r.pollutant) for r in rows if r.minutes == 60}
    return dict(
        readings=[
            r for r in rows if r.minutes or (r.station, r.pollutant) not in hourly
        ],
        detail=f"{len(locs)} nearby locations returned; up to three fixed stations inspected",
    )


async def cpcb(client, p):
    key = os.getenv("CPCB_API_KEY")
    if not key:
        return dict(
            status="needs key", detail="Set CPCB_API_KEY for the Indian monitoring feed"
        )
    city = next(
        (c for c, (a, b) in CITIES.items() if distance(p, Place(lat=a, lon=b)) <= 25),
        None,
    )
    if not city:
        return dict(
            status="coverage unknown",
            detail="Outside the configured OGD city search areas",
        )
    rows = []
    offset = 0
    while offset < 2000:
        data = (
            await get(
                client,
                "https://api.data.gov.in/resource/3b01bcb8-0b14-4abf-b6f2-c1bfd384ba69",
                params={
                    "api-key": key,
                    "format": "json",
                    "filters[city]": city,
                    "limit": 500,
                    "offset": offset,
                },
            )
        ).json()
        batch = data["records"]
        for rec in batch:
            try:
                raw = rec["last_update"]
                dt = datetime.strptime(raw, "%d-%m-%Y %H:%M:%S").replace(
                    tzinfo=ZoneInfo("Asia/Kolkata")
                )
                r = Reading(
                    source="CPCB",
                    station=rec["station"],
                    origin=rec["station"],
                    operator=rec.get("agency"),
                    lat=float(rec["latitude"]),
                    lon=float(rec["longitude"]),
                    pollutant=rec["pollutant_id"].lower().replace(".", ""),
                    value=float(rec.get("pollutant_avg", rec.get("avg_value"))),
                    unit=rec.get("pollutant_unit") or "unknown",
                    reported_at=dt.astimezone(timezone.utc),
                    retrieved_at=now(),
                    record_id=f"{rec['station']}/{raw}",
                )
                if distance(p, r) <= 25:
                    rows.append(r)
            except (TypeError, KeyError, ValueError):
                continue
        offset += len(batch)
        if len(batch) < 500 or offset >= int(data.get("total", offset)):
            break
    return dict(
        readings=rows,
        detail=f"{len(rows)} local records. Feed update time retained; averaging window unconfirmed.",
    )


async def firms(client, p):
    key = os.getenv("FIRMS_MAP_KEY")
    if not key:
        return dict(
            status="needs key", detail="Set FIRMS_MAP_KEY for satellite indicators"
        )
    bounds = f"{max(-180, p.lon - 3):.2f},{max(-90, p.lat - 3):.2f},{min(180, p.lon + 3):.2f},{min(90, p.lat + 3):.2f}"
    response = await get(
        client,
        f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/VIIRS_SNPP_NRT/{bounds}/3",
    )
    reader = csv.DictReader(io.StringIO(response.text))
    if "acq_date" not in (reader.fieldnames or []):
        raise ValueError("Invalid fire data")
    fires = []
    for r in reader:
        dt = datetime.strptime(
            r["acq_date"] + r["acq_time"].zfill(4), "%Y-%m-%d%H%M"
        ).replace(tzinfo=timezone.utc)
        fires.append(
            Fire(
                lat=float(r["latitude"]),
                lon=float(r["longitude"]),
                acquired_at=dt,
                sensor=r.get("instrument", "VIIRS") + " " + r.get("satellite", ""),
                confidence=r.get("confidence", "unreported"),
            )
        )
    return dict(fires=fires, detail=f"{len(fires)} thermal detections in search bounds")


ADAPTERS = {
    "CAMS": (lambda c, p: meteo(c, p, True), 10800),
    "Weather": (lambda c, p: meteo(c, p, False), 3600),
    "OpenAQ": (openaq, 1800),
    "CPCB": (cpcb, 3600),
    "FIRMS": (firms, 3600),
}


class Collector:
    def __init__(self):
        self.cache = OrderedDict()
        self.pending = {}
        self.cooldowns = {}
        self.limit = asyncio.Semaphore(8)

    async def fetch(self, source, p):
        key = (source, p.lat, p.lon)
        cached = self.cache.get(key)
        if cached and cached[0] > time.monotonic():
            return cached[1:]
        if key not in self.pending:
            task = asyncio.create_task(self.refresh(key, source, p, cached))
            self.pending[key] = task
            task.add_done_callback(lambda _: self.pending.pop(key, None))
        return await asyncio.shield(self.pending[key])

    async def refresh(self, key, source, p, cached):
        adapter, ttl = ADAPTERS[source]
        data = {}
        retrieved = None
        try:
            if self.cooldowns.get(source, 0) > time.monotonic():
                raise Cooldown(int(self.cooldowns[source] - time.monotonic()) + 1)
            async with self.limit, httpx.AsyncClient(timeout=10) as client:
                data = await asyncio.wait_for(adapter(client, p), timeout=55)
            retrieved = (
                now() if data.get("status", "available") == "available" else None
            )
            health = Health(
                source=source,
                status=data.get("status", "available"),
                detail=data["detail"],
                retrieved_at=retrieved,
                model=data.get("model"),
                resolution=data.get("resolution"),
                grid=data.get("grid"),
            )
        except (
            httpx.HTTPError,
            TimeoutError,
            ValueError,
            KeyError,
            TypeError,
            Cooldown,
        ) as e:
            ttl = int(e.args[0]) if isinstance(e, Cooldown) else 90
            if isinstance(e, Cooldown):
                self.cooldowns[source] = time.monotonic() + ttl
            data = cached[1] if cached else {}
            old = cached[2] if cached else None
            health = Health(
                source=source,
                status="cached after failure"
                if old and old.retrieved_at
                else "unavailable",
                detail="Upstream rate limit"
                if isinstance(e, Cooldown)
                else f"Collection failed ({type(e).__name__})",
                retrieved_at=old.retrieved_at if old else None,
                model=old.model if old else None,
                resolution=old.resolution if old else None,
                grid=old.grid if old else None,
            )
        self.cache[key] = (time.monotonic() + ttl, data, health)
        self.cache.move_to_end(key)
        while len(self.cache) > 180:
            self.cache.popitem(last=False)
        return data, health

    async def collect(self, p):
        p = Place(lat=round(p.lat, 1), lon=round(p.lon, 1))
        ds = Dataset(place=p, at=now(), mode="live")
        hours = {}
        for payload, health in await asyncio.gather(
            *(self.fetch(s, p) for s in ADAPTERS)
        ):
            ds.providers.append(health)
            ds.readings.extend(payload.get("readings", []))
            ds.fires.extend(payload.get("fires", []))
            for stamp, fields in payload.get("hours", {}).items():
                hours.setdefault(stamp, {}).update(fields)
        ds.hours = [Hour(valid_at=t, **h) for t, h in sorted(hours.items())]
        from .hysplit import jobs

        recorded = jobs()
        ds.providers.append(
            Health(
                source="HYSPLIT",
                status="available"
                if any(j.status == "completed" for j in recorded)
                else "waiting for results"
                if os.getenv("HYSPLIT_JOB_DIR")
                else "unconfigured",
                detail=f"{len(recorded)} authorized job records. Matching completed results take precedence over simplified transport.",
            )
        )
        return ds


collector = Collector()
