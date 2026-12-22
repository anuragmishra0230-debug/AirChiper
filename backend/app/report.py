from datetime import timedelta
from . import science
from .aqi import station_aqi
from .models import now
from .tutorial import assumptions


def report(ds, controls):
    t = science.truth(ds, controls.excluded)
    event = science.anomaly(ds, t)
    back = science.transport(ds, controls, event, True)
    forward = science.transport(ds, controls, None)
    if t["value"] is None:
        forward = dict(
            paths=[],
            evidence=[],
            status="No supported starting observation or regional estimate",
        )
    history = [
        h
        for h in ds.hours
        if ds.at - timedelta(hours=48) <= h.valid_at <= ds.at + timedelta(hours=48)
    ]
    current = next(
        (
            h
            for h in reversed(history)
            if 0 <= (ds.at - h.valid_at).total_seconds() < 3600
        ),
        None,
    )
    if any(f["supported"] for f in back["evidence"]):
        t["confidence"]["attribution"] = (
            "Thermal indicator consistent in time and location; source contribution unresolved"
        )
    actions = controls.actions if controls.actions is not None else assumptions()
    cure = science.optimize(actions, controls.budget, controls.capacity)
    missions = []
    if event:
        missions.append(
            dict(
                key="spike",
                title="Coordinate a station-data review",
                objective="Ask the monitoring agency to review the unusual PM2.5 hour and its baseline.",
                organizer="Local environmental monitoring office",
                evidence=f"{event['station']}: {event['value']:.1f} versus a same-hour median of {event['baseline']:.1f} µg/m³.",
            )
        )
    coarse = [
        h.pm10 - h.pm25
        for h in history
        if ds.at - timedelta(hours=6) < h.valid_at <= ds.at
        and h.pm25 is not None
        and h.pm10 is not None
    ]
    if sum(v >= 40 for v in coarse) >= 3:
        missions.append(
            dict(
                key="dust",
                title="Review neighborhood dust controls",
                objective="Coordinate an authorized review of dust-control practices and document operational changes.",
                organizer="Municipal environment office",
                evidence="Regional PM10 exceeded PM2.5 by at least 40 µg/m³ in three or more of the last six hours. This screening rule cannot identify the source.",
            )
        )
    if any(f["supported"] for f in back["evidence"]):
        missions.append(
            dict(
                key="waste",
                title="Request an official thermal-signal review",
                objective="Share acquisition times with the responsible agency and request an independent records check.",
                organizer="Municipal environment office",
                evidence="At least one thermal detection meets the trajectory time and distance screen. Fire type and contribution remain unknown.",
            )
        )
    if t["count"] == 0 and t["regional"] is not None:
        missions.append(
            dict(
                key="coverage",
                title="Review local monitoring coverage",
                objective="Ask the local agency for an inventory of reference stations and recent data availability.",
                organizer="Local monitoring agency",
                evidence="A regional PM2.5 estimate is available; the query found no eligible local monitoring hour.",
            )
        )
    if missions and cure["selected"]:
        from hashlib import sha256
        import json
        fingerprint=sha256(json.dumps(cure["selected"],sort_keys=True).encode()).hexdigest()[:16]
        missions.append(dict(key="plan-"+fingerprint,title="Coordinate the selected intervention plan",organizer="Local environment office and participating operators",objective="Confirm local factors and costs, assign the selected activities, then submit independent operating records.",evidence=missions[0]["evidence"],plan=cure,planning_inputs=dict(budget=controls.budget,capacity=controls.capacity,actions=[a.model_dump() for a in actions])))
    for m in missions:
        m["baseline_at"]=t["valid_at"].isoformat() if t["count"] and t["valid_at"] else None
        m["baseline_ground"]=t["value"] if t["count"] else None
        m["baseline_sites"]=sorted({row["origin"] for row in t["audit"] if row["accepted"]})
    return dict(
        mode=ds.mode,
        place=ds.place,
        at=ds.at,
        computed_at=now(),
        providers=ds.providers,
        truth=t,
        event=event,
        rewind=back,
        shadow=forward,
        parallel=science.parallel(ds, controls),
        cure=cure,
        actions=actions,
        missions=missions,
        history=history,
        current=current,
        fires=ds.fires[:500],
        aqi=station_aqi(ds, controls.excluded),
    )
