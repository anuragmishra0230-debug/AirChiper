import hashlib
import json
import os
from datetime import timezone
from statistics import mean
from dotenv import load_dotenv
from sqlalchemy import (
    JSON,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    UniqueConstraint,
    create_engine,
    select,
)
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.dialects.postgresql import insert as pg_insert
from .science import normalized, identity

load_dotenv()
engine = create_engine(
    os.getenv("DATABASE_URL", "sqlite:///./aerocipher.db"), pool_pre_ping=True
)
meta = MetaData()


def table(name, *cols):
    return Table(name, meta, Column("id", String(128), primary_key=True), *cols)


def string(name):
    return Column(name, String(240), nullable=False)


def fk(name, target):
    return Column(name, String(128), ForeignKey(target + ".id"), nullable=False)


providers = table("providers", string("name"))
stations = table(
    "stations", string("origin"), Column("lat", Float), Column("lon", Float)
)
measurements = table(
    "measurements",
    fk("station", "stations"),
    fk("provider", "providers"),
    string("region"),
    string("pollutant"),
    Column("observed_at", String(240)),
    Column("reported_at", String(240)),
    string("retrieved_at"),
    Column("minutes", Integer),
    Column("ug_m3", Float),
    Column("payload", JSON),
)
runs = table(
    "ingestion_runs",
    fk("provider", "providers"),
    string("region"),
    string("status"),
    string("processed_at"),
    Column("payload", JSON),
)
forecasts = table(
    "forecasts",
    fk("provider", "providers"),
    string("region"),
    string("issued_at"),
    string("valid_at"),
    string("pollutant"),
    Column("value", Float),
)
weather = table(
    "weather_hours",
    string("region"),
    string("valid_at"),
    string("retrieved_at"),
    Column("payload", JSON),
)
fires = table("satellite_detections", string("acquired_at"), Column("payload", JSON))
analyses = table(
    "analysis_results",
    string("kind"),
    string("region"),
    string("computed_at"),
    Column("payload", JSON),
)
evaluations = table(
    "model_evaluations",
    fk("forecast", "forecasts"),
    string("region"),
    string("pollutant"),
    string("valid_at"),
    Column("error", Float),
)
calibrations = table(
    "calibration_versions",
    string("region"),
    string("trained_through"),
    Column("samples", Integer),
    Column("bias", Float),
)
accounts = table("community_accounts", string("role"), string("created_at"))
missions = table(
    "community_missions",
    string("region"),
    string("title"),
    string("status"),
    Column("evidence", JSON),
    string("created_at"),
)
joins = table(
    "mission_participants",
    fk("mission", "community_missions"),
    fk("account", "community_accounts"),
    string("joined_at"),
    UniqueConstraint("mission", "account"),
)
outcomes = table(
    "operational_outcomes",
    fk("mission", "community_missions"),
    string("submitted_by"),
    string("reference"),
    string("description"),
    string("status"),
    Column("verified_by", String(128)),
)
audit = table(
    "audit_log", string("actor"), string("action"), string("record"), string("at")
)
Index(
    "ix_forecasts_region_pollutant_valid_issued",
    forecasts.c.region,
    forecasts.c.pollutant,
    forecasts.c.valid_at,
    forecasts.c.issued_at,
)
Index(
    "ix_analysis_region_kind_at",
    analyses.c.region,
    analyses.c.kind,
    analyses.c.computed_at,
)
Index(
    "ix_evaluation_region_pollutant_valid",
    evaluations.c.region,
    evaluations.c.pollutant,
    evaluations.c.valid_at,
)
Index("ix_mission_region_created", missions.c.region, missions.c.created_at)


def stamp(t):
    return t.astimezone(timezone.utc).isoformat()


def uid(*values):
    return hashlib.sha256(
        json.dumps(values, sort_keys=True, default=str).encode()
    ).hexdigest()


def put(c, t, rows):
    if not rows:
        return
    statement = (sqlite_insert if c.dialect.name == "sqlite" else pg_insert)(
        t
    ).on_conflict_do_nothing()
    c.execute(statement, rows)


def region(p):
    return f"{p.lat:.1f},{p.lon:.1f}"


def persist(ds):
    if ds.mode != "live":
        raise ValueError("Only live collection can enter the observation store")
    reg = region(ds.place)
    with engine.begin() as c:
        from .archive import save

        save(c, ds)
        put(c, providers, [dict(id=h.source, name=h.source) for h in ds.providers])
        put(
            c,
            runs,
            [
                dict(
                    id=uid(reg, h.source, h.status, h.retrieved_at or ds.at.date()),
                    provider=h.source,
                    region=reg,
                    status=h.status,
                    processed_at=stamp(ds.at),
                    payload=h.model_dump(mode="json"),
                )
                for h in ds.providers
            ],
        )
        put(
            c,
            stations,
            [
                dict(id=uid(identity(r)), origin=r.origin, lat=r.lat, lon=r.lon)
                for r in ds.readings
            ],
        )
        put(
            c,
            measurements,
            [
                dict(
                    id=uid(r.source, r.record_id, r.observed_at, r.minutes, r.value),
                    station=uid(identity(r)),
                    provider=r.source,
                    region=reg,
                    pollutant=r.pollutant,
                    observed_at=stamp(r.observed_at) if r.observed_at else None,
                    reported_at=stamp(r.reported_at) if r.reported_at else None,
                    retrieved_at=stamp(r.retrieved_at),
                    minutes=r.minutes,
                    ug_m3=normalized(r),
                    payload=r.model_dump(mode="json"),
                )
                for r in ds.readings
            ],
        )
        sources = {h.source: h for h in ds.providers}
        air = sources.get("CAMS")
        met = sources.get("Weather")
        if air and air.retrieved_at:
            issued = stamp(air.retrieved_at)
            rows = []
            for h in ds.hours:
                if h.valid_at <= air.retrieved_at:
                    continue
                for pol in ("pm25", "pm10", "no2", "so2", "co", "o3"):
                    value = getattr(h, pol)
                    if value is not None:
                        rows.append(
                            dict(
                                id=uid(reg, issued, h.valid_at, pol),
                                provider="CAMS",
                                region=reg,
                                issued_at=issued,
                                valid_at=stamp(h.valid_at),
                                pollutant=pol,
                                value=value,
                            )
                        )
            put(c, forecasts, rows)
        if met and met.retrieved_at:
            put(
                c,
                weather,
                [
                    dict(
                        id=uid(reg, h.valid_at, met.retrieved_at),
                        region=reg,
                        valid_at=stamp(h.valid_at),
                        retrieved_at=stamp(met.retrieved_at),
                        payload=h.model_dump(mode="json"),
                    )
                    for h in ds.hours
                    if h.speed is not None
                ],
            )
        put(
            c,
            fires,
            [
                dict(
                    id=uid(f.lat, f.lon, f.acquired_at, f.sensor),
                    acquired_at=stamp(f.acquired_at),
                    payload=f.model_dump(mode="json"),
                )
                for f in ds.fires
            ],
        )
        # One evaluation per region/hour/pollutant. Average adjacent forecast endpoints
        # to approximate the corresponding station hour. Both available before it began.
        from datetime import timedelta
        from statistics import median

        groups = {}
        for r in ds.readings:
            v = normalized(r)
            if (
                r.observed_at
                and r.minutes == 60
                and v is not None
                and v >= 0
                and r.observed_at <= ds.at
            ):
                groups.setdefault((r.observed_at, r.pollutant), {})[identity(r)] = v
        pairs = []
        from collections import defaultdict

        vintages = defaultdict(dict)
        if groups:
            ends = [end for end, _ in groups]
            window = select(forecasts).where(
                forecasts.c.region == reg,
                forecasts.c.valid_at >= stamp(min(ends) - timedelta(hours=1)),
                forecasts.c.valid_at <= stamp(max(ends)),
            )
            for f in c.execute(window).mappings():
                vintages[(f["valid_at"], f["pollutant"])][f["issued_at"]] = f
        for (end, pol), values in groups.items():
            start = stamp(end - timedelta(hours=1))
            begin_rows = vintages[(start, pol)]
            end_rows = vintages[(stamp(end), pol)]
            issue = max(
                (i for i in begin_rows.keys() & end_rows.keys() if i < start),
                default=None,
            )
            if issue is None:
                continue
            f = end_rows[issue]
            average = (begin_rows[issue]["value"] + f["value"]) / 2
            pairs.append(
                dict(
                    id=uid(reg, end, pol),
                    forecast=f["id"],
                    region=reg,
                    pollutant=pol,
                    valid_at=stamp(end),
                    error=average - median(values.values()),
                )
            )
        put(c, evaluations, pairs)


def accuracy(reg, pol="pm25"):
    with engine.begin() as c:
        rows = (
            c.execute(
                select(evaluations)
                .where(evaluations.c.region == reg, evaluations.c.pollutant == pol)
                .order_by(evaluations.c.valid_at)
            )
            .mappings()
            .all()
        )
        if len(rows) < 30:
            return dict(
                n=len(rows),
                mae=None,
                rmse=None,
                status="Requires 30 matched independent ground hours",
                calibration=None,
            )
        errors = [r["error"] for r in rows]
        split = int(len(errors) * 0.8)
        bias = mean(errors[:split])
        held = errors[split:]
        raw = mean(abs(x) for x in held)
        corrected = mean(abs(x - bias) for x in held)
        version = uid(reg, pol, rows[split - 1]["valid_at"])
        put(
            c,
            calibrations,
            [
                dict(
                    id=version,
                    region=reg,
                    trained_through=rows[split - 1]["valid_at"],
                    samples=split,
                    bias=bias,
                )
            ],
        )
        return dict(
            n=len(rows),
            mae=mean(abs(x) for x in errors),
            rmse=mean(x * x for x in errors) ** 0.5,
            status=f"CAMS Global {pol.upper()} against regional station medians",
            calibration=dict(
                version=version,
                train=split,
                holdout=len(held),
                bias=bias,
                raw_mae=raw,
                adjusted_mae=corrected,
                improves=corrected < raw,
            ),
        )
