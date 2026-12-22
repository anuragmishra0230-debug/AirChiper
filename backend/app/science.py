from collections import defaultdict
from datetime import timedelta
from math import asin, atan2, cos, degrees, radians, sin, sqrt
from statistics import median
import numpy as np
from ortools.sat.python import cp_model
from .models import Place

PM = "pm25"


def distance(a, b):
    dlat, dlon = radians(b.lat - a.lat), radians(b.lon - a.lon)
    h = (
        sin(dlat / 2) ** 2
        + cos(radians(a.lat)) * cos(radians(b.lat)) * sin(dlon / 2) ** 2
    )
    return 12742 * asin(sqrt(min(1, h)))


def advance(p, bearing, km):
    phi, theta, d = radians(p.lat), radians(bearing), km / 6371
    lat = asin(max(-1, min(1, sin(phi) * cos(d) + cos(phi) * sin(d) * cos(theta))))
    lon = radians(p.lon) + atan2(
        sin(theta) * sin(d) * cos(phi), cos(d) - sin(phi) * sin(lat)
    )
    # Stop trajectories outside the supported analysis grid.
    if abs(degrees(lat)) > 89:
        return None
    return Place(lat=degrees(lat), lon=(degrees(lon) + 180) % 360 - 180)


def normalized(row):
    unit = (
        row.unit.lower()
        .replace("μ", "u")
        .replace("µ", "u")
        .replace("³", "3")
        .replace(" ", "")
    )
    factor = {"ug/m3": 1, "mg/m3": 1000, "ng/m3": 0.001}.get(unit)
    return None if factor is None or row.value is None else row.value * factor


def identity(r):
    return (
        "".join(c for c in r.origin.casefold() if c.isalnum()),
        round(r.lat, 2),
        round(r.lon, 2),
    )


def truth(ds, excluded):
    history = defaultdict(list)
    for r in ds.readings:
        if r.pollutant == PM and r.source not in excluded:
            history[(r.source, identity(r))].append(r)
    audit, candidates = [], []
    for _, series in sorted(history.items()):
        series.sort(key=lambda x: x.observed_at or x.reported_at or x.retrieved_at)
        r = series[-1]
        age = (ds.at - r.observed_at).total_seconds() / 3600 if r.observed_at else None
        val = normalized(r)
        flags = []
        if val is None:
            flags.append("Unknown unit or missing value")
        elif val < 0:
            flags.append("Negative mass concentration")
        if r.minutes != 60:
            flags.append("Unconfirmed or incompatible averaging window")
        if age is None:
            flags.append("Observation time unreported")
        elif age < 0 or age > 3:
            flags.append("Future or stale observation")
        if distance(ds.place, r) > 25:
            flags.append("Outside 25 km comparison radius")
        tail = [normalized(x) for x in series[-6:]]
        if len(tail) == 6 and len(set(tail)) == 1:
            flags.append("Six identical recent values")
        note = ""
        if (
            val is not None
            and len(tail) > 1
            and tail[-2] is not None
            and abs(val - tail[-2]) > 50
        ):
            note = "Abrupt change; inspect the underlying series."
        audit.append(
            dict(
                **r.model_dump(), normalized=val, flags=flags, note=note, accepted=False
            )
        )
        if not flags:
            candidates.append((r, val, len(audit) - 1))
    # Compare only measurements ending in the same hour, with a single vote per site.
    end = max((r.observed_at for r, _, _ in candidates), default=None)
    values = []
    groups = []
    for r, val, pos in candidates:
        if r.observed_at != end:
            audit[pos]["flags"].append("Earlier comparison hour")
            continue
        group = next(
            (
                g
                for g in groups
                if identity(g[0][0]) == identity(r) or distance(g[0][0], r) < 0.1
            ),
            None,
        )
        if group is None:
            groups.append([(r, val, pos)])
        else:
            group.append((r, val, pos))
    for group in groups:
        # Co-located copies cannot establish independence or resolve a disagreement.
        vals = [v for _, v, _ in group]
        if max(vals) - min(vals) > 0.01:
            for _, _, pos in group:
                audit[pos]["flags"].append("Contradictory co-located copies")
            continue
        r, value, pos = group[0]
        values.append(value)
        audit[pos]["accepted"] = True
        for _, _, pos in group[1:]:
            audit[pos]["flags"].append("Republished station")
    conflict = len(values) > 1 and max(values) - min(values) > max(
        10, 0.20 * median(values)
    )
    recent = [
        h
        for h in ds.hours
        if 0 <= (ds.at - h.valid_at).total_seconds() < 3600 and h.pm25 is not None
    ]
    model = recent[-1] if recent and "CAMS" not in excluded else None
    return dict(
        value=round(median(values), 2) if values else (model.pm25 if model else None),
        kind="Ground observation median"
        if values
        else ("Regional model estimate" if model else "Insufficient evidence"),
        valid_at=end if values else (model.valid_at if model else None),
        count=len(values),
        interval=[min(values), max(values)] if values else [],
        audit=audit,
        regional=model.pm25 if model else None,
        model_valid_at=model.valid_at if model else None,
        confidence=dict(
            freshness=(
                (
                    "Delayed: 1–3 hours old"
                    if (ds.at - end).total_seconds() > 3600
                    else "Current station hour"
                )
                if values
                else "Valid this hour"
                if model
                else "Unavailable"
            ),
            quality=(
                "Stations disagree"
                if conflict
                else "Single independent station"
                if len(values) == 1
                else "Independent stations available"
                if values
                else "No eligible ground observations"
            ),
            geography="Within 25 km"
            if values
            else "Regional grid only; terrain may be unresolved"
            if model
            else "Unknown",
            model="Requires independent evaluation",
            attribution="Undetermined",
        ),
    )


def anomaly(ds, t):
    accepted = [r for r in t["audit"] if r["accepted"]]
    events = []
    for current in accepted:
        at = current["observed_at"]
        series = {
            r.observed_at: normalized(r)
            for r in ds.readings
            if r.observed_at
            and r.source == current["source"]
            and r.origin == current["origin"]
            and r.pollutant == PM
            and r.minutes == 60
            and at - timedelta(days=30) <= r.observed_at < at
            and r.observed_at.hour == at.hour
        }
        vals = [v for v in series.values() if v is not None and v >= 0]
        if len(vals) < 7:
            continue
        center = median(vals)
        mad = median(abs(v - center) for v in vals)
        excess = current["normalized"] - center
        if excess > max(10, 3 * 1.4826 * mad):
            events.append(
                dict(
                    at=at,
                    value=current["normalized"],
                    baseline=center,
                    excess=excess,
                    n=len(vals),
                    station=current["station"],
                    lat=current["lat"],
                    lon=current["lon"],
                )
            )
    return max(events, key=lambda x: x["excess"], default=None)


def transport(ds, controls, event, back=False):
    at = event["at"] if back and event else ds.at
    p = Place(lat=event["lat"], lon=event["lon"]) if back and event else ds.place
    if back and not event:
        return dict(
            paths=[],
            evidence=[],
            status="No validated anomaly with a sufficient historical baseline",
        )
    start = at.replace(minute=0, second=0, microsecond=0)
    hours = {h.valid_at: h for h in ds.hours}
    paths = []
    for variant in [-15, 0, 15]:
        here = p
        points = [dict(**p.model_dump(), at=start)]
        for i in range(controls.hours):
            sample = start + timedelta(hours=-i - 1 if back else i)
            h = hours.get(sample)
            if not h or h.speed is None or h.direction is None:
                break
            bearing = (
                h.direction + (0 if back else 180) + controls.direction_delta + variant
            )
            here = advance(here, bearing, h.speed * 3.6)
            if here is None:
                break
            points.append(
                dict(
                    **here.model_dump(),
                    at=start + timedelta(hours=(-1 if back else 1) * (i + 1)),
                    speed=h.speed,
                    direction=h.direction,
                )
            )
        paths.append(points)
    from .hysplit import match

    supplied = match(ds, controls, event, back)
    if supplied:
        paths, status = supplied
    else:
        status = (
            "Hourly 10 m winds at one grid cell; ±15° sensitivity paths. Mixing, deposition and terrain are unresolved."
            if len(paths[1]) > 1
            else "Insufficient wind data"
        )
    center_path = paths[len(paths) // 2]
    evidence = []
    if back:
        for f in ds.fires:
            nearest = min(
                center_path,
                key=lambda q: abs((q["at"] - f.acquired_at).total_seconds()),
            )
            gap = distance(f, Place(lat=nearest["lat"], lon=nearest["lon"]))
            timely = center_path[-1]["at"] <= f.acquired_at <= at
            reason = (
                "Outside investigated time window"
                if not timely
                else "Outside 25 km screening corridor"
                if gap > 25
                else "Consistent in time and position; contribution unconfirmed"
            )
            evidence.append(
                dict(
                    **f.model_dump(),
                    gap_km=round(gap, 1),
                    supported=timely and gap <= 25,
                    reason=reason,
                )
            )
    evidence.sort(key=lambda f: (not f["supported"], f["gap_km"]))
    from .settlements import nearby

    return dict(
        paths=paths,
        evidence=evidence,
        status=status,
        communities=[] if back else nearby(center_path),
    )


def parallel(ds, controls):
    past = [
        h
        for h in ds.hours
        if h.valid_at <= ds.at
        and all(
            getattr(h, k) is not None
            for k in ("pm25", "direction", "speed", "temp", "rh", "rain")
        )
    ]
    byday = {
        h.valid_at.date().isoformat(): h for h in past if h.valid_at.hour == ds.at.hour
    }
    if controls.comparison_period == "day":
        grouped = defaultdict(list)
        for h in past:
            grouped[h.valid_at.date().isoformat()].append(h)
        byday = {}
        for day, rows in grouped.items():
            if len(rows) < 18:
                continue
            # Equal hourly weights, vector-averaged wind, accumulated rain.
            u = np.mean([h.speed * sin(radians(h.direction)) for h in rows])
            v = np.mean([h.speed * cos(radians(h.direction)) for h in rows])
            from .models import Hour

            byday[day] = Hour(
                valid_at=rows[-1].valid_at,
                pm25=float(np.mean([h.pm25 for h in rows])),
                speed=float(np.mean([h.speed for h in rows])),
                direction=degrees(atan2(u, v)) % 360,
                temp=float(np.mean([h.temp for h in rows])),
                rh=float(np.mean([h.rh for h in rows])),
                rain=sum(h.rain for h in rows),
            )
    days = sorted(byday, reverse=True)
    target = byday.get(controls.target_day or (days[0] if days else ""))
    prior = [h for h in byday.values() if target and h.valid_at < target.valid_at]
    result = dict(
        days=days,
        n=len(prior),
        matches=[],
        target=target,
        method="Same UTC hour, earlier days only. Robust-scaled weather distance. Pollution comparison uses regional model estimates.",
    )
    if controls.comparison_period == "day":
        result["method"] = (
            "UTC daily means from at least 18 valid hours, vector-averaged wind direction and accumulated rainfall. Earlier comparison days only."
        )
    if not target or len(prior) < 5:
        return result

    def features(h):
        d = radians(h.direction)
        return [
            h.speed * sin(d),
            h.speed * cos(d),
            h.temp,
            h.rh,
            h.rain,
            sin(2 * np.pi * h.valid_at.timetuple().tm_yday / 365),
            cos(2 * np.pi * h.valid_at.timetuple().tm_yday / 365),
        ]

    x = np.array([features(h) for h in prior])
    scale = np.maximum(
        np.percentile(x, 75, axis=0) - np.percentile(x, 25, axis=0),
        [1, 1, 1, 5, 1, 0.25, 0.25],
    )
    delta = (x - features(target)) / scale
    weights = [controls.wind_weight] * 2 + [1, 1, 1, 0.25, 0.25]
    distances = np.sqrt(np.average(delta**2, axis=1, weights=weights))
    for d, h in sorted(zip(distances, prior), key=lambda item: item[0]):
        if h.pm25 < target.pm25:
            result["matches"].append(
                dict(
                    day=h.valid_at.date(),
                    distance=round(float(d), 3),
                    difference=round(target.pm25 - h.pm25, 2),
                    hour=h,
                )
            )
    result["matches"] = result["matches"][:5]

    def ground(stamp):
        stations = defaultdict(dict)
        daily = controls.comparison_period == "day"
        for r in ds.readings:
            v = normalized(r)
            if r.observed_at is None:
                continue
            same_window = (
                r.observed_at.date() == stamp.date()
                if daily
                else r.observed_at == stamp
            )
            if (
                r.pollutant == PM
                and r.source not in controls.excluded
                and r.minutes == 60
                and same_window
                and r.observed_at <= ds.at
                and v is not None
                and v >= 0
                and distance(r, ds.place) <= 25
            ):
                stations[identity(r)].setdefault(r.observed_at, v)
        return {
            site: sum(vals.values()) / len(vals)
            for site, vals in stations.items()
            if len(vals) >= (18 if daily else 1)
        }

    target_ground = ground(target.valid_at)
    fire_source = next((p for p in ds.providers if p.source == "FIRMS"), None)

    def fire_count(stamp):
        if not fire_source or fire_source.status not in ("available", "simulated"):
            return None
        # Only compare complete UTC calendar days inside the collected FIRMS window.
        if ds.mode == "live" and not 1 <= (ds.at.date() - stamp.date()).days <= 2:
            return None
        return sum(
            f.acquired_at.date() == stamp.date() and distance(ds.place, f) <= 100
            for f in ds.fires
        )

    for match in result["matches"]:
        observed = ground(match["hour"].valid_at)
        common = target_ground.keys() & observed.keys()
        match["station_count"] = len(common)
        match["ground_difference"] = (
            round(median(target_ground[k] - observed[k] for k in common), 2)
            if common
            else None
        )
        f1, f2 = fire_count(target.valid_at), fire_count(match["hour"].valid_at)
        match["fire_difference"] = (
            f1 - f2 if f1 is not None and f2 is not None else None
        )
    return result


def optimize(actions, budget, capacity):
    # Mutually exclusive implementation levels for each intervention (25% steps).
    model = cp_model.CpModel()
    options = []
    for a in actions:
        levels = []
        for level in (25, 50, 75, 100):
            if not a.enabled or level > a.intensity:
                continue
            v = model.new_bool_var(f"option_{len(options)}")
            kg = a.activity * a.factor * level / 100
            options.append(
                (
                    v,
                    a,
                    level,
                    int(np.ceil(a.cost * level / 100)),
                    int(np.ceil(a.hours * level / 100)),
                    kg,
                )
            )
            levels.append(v)
        model.add(sum(levels) <= 1)
    model.add(sum(x[0] * x[3] for x in options) <= budget)
    model.add(sum(x[0] * x[4] for x in options) <= capacity)
    model.maximize(sum(x[0] * round(x[5] * 1000000) for x in options))
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    chosen = (
        []
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        else [
            dict(
                name=a.name,
                level=l,
                cost=c,
                hours=h,
                kg=k,
                low=k * (1 - a.uncertainty),
                high=k * (1 + a.uncertainty),
                activity=a.activity * l / 100,
                unit=a.unit,
            )
            for v, a, l, c, h, k in options
            if solver.value(v)
        ]
    )
    return dict(
        selected=chosen,
        cost=sum(a["cost"] for a in chosen),
        hours=sum(a["hours"] for a in chosen),
        kg=sum(a["kg"] for a in chosen),
        low=sum(a["low"] for a in chosen),
        high=sum(a["high"] for a in chosen),
        status=solver.status_name(status),
        assumption="One planning period. Linear costs and independent, non-overlapping PM2.5 activities; uncertainty ranges are sensitivity assumptions.",
    )
