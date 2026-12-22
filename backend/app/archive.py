"""Replay immutable live snapshots as isolated, read-only tutorial inputs."""

from sqlalchemy import select
from . import db
from .models import Dataset, Place


def save(c, ds):
    if ds.mode != "live":
        raise ValueError("Only operational data can be archived")
    if not ds.hours and not ds.readings and not ds.fires:
        return
    key = db.uid(
        "archive",
        db.region(ds.place),
        [(h.source, h.retrieved_at) for h in ds.providers],
    )
    db.put(
        c,
        db.analyses,
        [
            dict(
                id=key,
                kind="collection snapshot",
                region=db.region(ds.place),
                computed_at=db.stamp(ds.at),
                payload=ds.model_dump(mode="json"),
            )
        ],
    )


def list_snapshots(place):
    reg = db.region(Place(lat=round(place.lat, 1), lon=round(place.lon, 1)))
    with db.engine.connect() as c:
        return [
            dict(row)
            for row in c.execute(
                select(
                    db.analyses.c.id, db.analyses.c.computed_at, db.analyses.c.region
                )
                .where(
                    db.analyses.c.kind == "collection snapshot",
                    db.analyses.c.region == reg,
                )
                .order_by(db.analyses.c.computed_at.desc())
                .limit(40)
            ).mappings()
        ]


def restore(key):
    with db.engine.connect() as c:
        payload = c.execute(
            select(db.analyses.c.payload).where(
                db.analyses.c.id == key, db.analyses.c.kind == "collection snapshot"
            )
        ).scalar()
    if not payload:
        return None
    ds = Dataset.model_validate(payload)
    ds.mode = "tutorial"
    return ds


def persist_summary(ds, obj):
    if ds.mode != "live":
        raise ValueError("Simulation cannot enter operational analyses")
    from fastapi.encoders import jsonable_encoder

    fingerprint = [(p.source, p.status, p.retrieved_at) for p in ds.providers]
    rows = []
    for kind in ("truth", "event", "rewind", "shadow", "parallel", "cure", "missions"):
        value = obj[kind]
        if value is not None:
            rows.append(
                dict(
                    id=db.uid(
                        db.region(ds.place),
                        kind,
                        fingerprint,
                        ds.at.replace(minute=0, second=0, microsecond=0),
                    ),
                    kind=kind,
                    region=db.region(ds.place),
                    computed_at=db.stamp(obj["computed_at"]),
                    payload=jsonable_encoder(value),
                )
            )
    with db.engine.begin() as c:
        db.put(c, db.analyses, rows)
