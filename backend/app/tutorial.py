"""Synthetic inputs are generated deterministically and never ingested into the live store."""

from datetime import timedelta
from math import sin
from .models import Action, Dataset, Fire, Health, Hour, Place, Reading, Scenario
from .science import advance
import json
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
PRESETS = {
    k: (v["title"], v["overrides"])
    for k, v in json.loads(
        (FIXTURES / "scenarios.json").read_text(encoding="utf8")
    ).items()
}
WEATHER = json.loads((FIXTURES / "synthetic-weather.json").read_text(encoding="utf8"))[
    "hours"
]


def assumptions():
    return [
        Action(name=name, unit=unit, activity=a, factor=f, cost=c, hours=h)
        for name, unit, a, f, c, h in [
            ("Reduce vehicle idling", "engine-hours", 160, 0.006, 9000, 16),
            ("Avoid vehicle trips", "vehicle-km", 4800, 0.00012, 12000, 12),
            ("Control construction dust", "treated site-days", 30, 0.12, 26000, 40),
            ("Divert open waste burning", "kg waste diverted", 420, 0.008, 22000, 36),
            ("Coordinate collection routes", "vehicle-km saved", 950, 0.0003, 8000, 14),
        ]
    ]


def scenario(key):
    return Scenario(preset=key, **PRESETS[key][1])


def simulate(s):
    p = Place(lat=s.lat, lon=s.lon)
    at = s.at.replace(minute=0, second=0, microsecond=0)
    ds = Dataset(mode="tutorial", at=at, place=p)
    stations = [
        ("Station A", "Monitor A", 0),
        ("Station B", "Monitor B", s.disagreement),
    ]
    if s.preset == "conflict":
        stations += [("Station A", f"Mirror {i}", 0) for i in range(1, 5)] + [
            ("Station C", "Monitor C", s.disagreement)
        ]
    for baseline in WEATHER:
        offset = baseline["offset"]
        dt = at + timedelta(hours=offset)
        wave = baseline["wave"]
        base = max(0, s.pm25 * (0.58 + 0.13 * wave))
        pm = s.pm25 if offset == 0 else base
        h = Hour(
            valid_at=dt,
            pm25=round(pm, 2),
            pm10=round(s.pm10 * (1 + 0.08 * sin(offset)), 2),
            no2=s.no2,
            so2=s.so2,
            co=s.co,
            o3=s.o3,
            speed=s.speed * baseline["wind_speed_multiplier"],
            direction=(s.direction + baseline["wind_direction_offset"]) % 360,
            temp=round(22 + 3 * wave, 1),
            rh=max(0, min(100, s.rh + baseline["humidity_offset"])),
            rain=s.rain,
        )
        ds.hours.append(h)
        if offset > 0 or not s.stations:
            continue
        for st, src, extra in stations:
            coords = (
                advance(
                    p, 90, 0 if st == "Station A" else 2 if st == "Station B" else 4
                )
                or p
            )
            observed = dt - timedelta(hours=s.stale)
            for pol in (
                ("pm25", "pm10", "no2", "so2", "co", "o3")
                if offset >= -24 and not src.startswith("Mirror")
                else ("pm25",)
            ):
                val = (
                    (pm + extra + (s.spike if offset == 0 else 0))
                    if pol == "pm25"
                    else getattr(h, pol)
                )
                ds.readings.append(
                    Reading(
                        **coords.model_dump(),
                        source=src,
                        station=st,
                        origin=st,
                        pollutant=pol,
                        value=round(val, 2),
                        unit="µg/m³",
                        minutes=60,
                        observed_at=observed,
                        retrieved_at=at,
                        record_id=f"{st}/{pol}/{observed.isoformat()}",
                    )
                )
    if s.fire_enabled:
        pos = advance(p, s.direction, abs(s.fire_age) * 3.6 * s.speed) or p
        if s.fire_lat is not None:
            pos = Place(lat=s.fire_lat, lon=s.fire_lon)
        ds.fires.append(
            Fire(
                **pos.model_dump(),
                sensor="Synthetic VIIRS-like signal",
                acquired_at=at - timedelta(hours=s.fire_age),
                confidence="Scenario input",
            )
        )
    ds.providers = [
        Health(
            source=n,
            status="simulated",
            detail="Deterministic tutorial input",
            retrieved_at=at,
        )
        for n in [
            "CAMS",
            "Weather",
            *(sorted(set(r.source for r in ds.readings))),
            "FIRMS",
        ]
    ]
    return ds
