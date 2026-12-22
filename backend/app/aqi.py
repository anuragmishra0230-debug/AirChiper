"""CPCB station subindices. Withhold open-ended ranges without a numeric endpoint."""

from datetime import timedelta
from .science import normalized, identity

BOUNDS = {
    "pm25": [30, 60, 90, 120, 250],
    "pm10": [50, 100, 250, 350, 430],
    "no2": [40, 80, 180, 280, 400],
    "so2": [40, 80, 380, 800, 1600],
    "co": [1, 2, 10, 17, 34],
    "o3": [50, 100, 168, 208, 748],
    "nh3": [200, 400, 800, 1200, 1800],
    "pb": [0.5, 1, 2, 3, 3.5],
}
AQ = [(0, 50), (51, 100), (101, 200), (201, 300), (301, 400)]


def index(pol, value):
    # CPCB uses decimal CO boundaries and integer concentrations for the other pollutants.
    from decimal import Decimal, ROUND_HALF_UP

    step = 0.1 if pol in ("co", "pb") else 1
    v = float(
        Decimal(str(value)).quantize(
            Decimal("0.1" if pol in ("co", "pb") else "1"), rounding=ROUND_HALF_UP
        )
    )
    for i, hi in enumerate(BOUNDS[pol]):
        if v <= hi:
            lo = 0 if i == 0 else BOUNDS[pol][i - 1] + step
            a, b = AQ[i]
            return round(a + (b - a) * (v - lo) / (hi - lo))
    return None


def station_aqi(ds, excluded):
    stations = {}
    end = ds.at.replace(minute=0, second=0, microsecond=0)
    for r in ds.readings:
        if (
            r.observed_at is None
            or r.source in excluded
            or r.pollutant not in BOUNDS
            or r.minutes != 60
        ):
            continue
        value = normalized(r)
        if value is None or value < 0 or r.observed_at.minute or r.observed_at.second:
            continue
        h = 8 if r.pollutant in ["co", "o3"] else 24
        if not end - timedelta(hours=h) < r.observed_at <= end:
            continue
        station = stations.setdefault(identity(r), (r.station, {}))[1]
        station.setdefault(r.pollutant, {}).setdefault(r.observed_at, value)
    result = []
    for name, series in stations.values():
        scores = {}
        upper = set()
        ambiguous = False
        for pol, vals in series.items():
            if pol == "o3" and vals.get(end, 0) > 208:
                avg = vals[end]
            else:
                if len(vals) < (8 if pol in ["co", "o3"] else 16):
                    continue
                avg = sum(vals.values()) / len(vals) / (1000 if pol == "co" else 1)
                if pol == "o3" and avg > 208:
                    ambiguous = True
                    continue
            score = index(pol, avg)
            if score is None:
                upper.add(pol)
            else:
                scores[pol] = score
        available = set(scores) | upper
        eligible = len(available) >= 3 and bool({"pm25", "pm10"} & available)
        aqi = (
            max(scores.values())
            if scores and eligible and not upper and not ambiguous
            else None
        )
        category = (
            "Severe"
            if upper and eligible
            else next(
                (
                    name
                    for lim, name in [
                        (50, "Good"),
                        (100, "Satisfactory"),
                        (200, "Moderate"),
                        (300, "Poor"),
                        (400, "Very poor"),
                    ]
                    if aqi is not None and aqi <= lim
                ),
                None,
            )
        )
        reason = (
            "Eligible"
            if aqi is not None
            else "Open-ended severe band; numeric index withheld"
            if category == "Severe"
            else "Insufficient compatible averaging windows"
        )
        result.append(
            dict(
                station=name,
                subindices=scores,
                aqi=aqi,
                category=category,
                reason=reason,
            )
        )
    return result
