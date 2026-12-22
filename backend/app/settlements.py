"""Approximate distance from catalogued settlements to hourly transport segments."""

import json
from functools import lru_cache
from pathlib import Path
import numpy as np


@lru_cache(maxsize=1)
def catalog():
    path = Path(__file__).resolve().parents[2] / "frontend/public/geography/places.json"
    with path.open(encoding="utf8") as f:
        places = json.load(f)
    return (
        places,
        np.array([r["lat"] for r in places]),
        np.array([r["lon"] for r in places]),
    )


def nearby(path):
    if len(path) < 2:
        return []
    places, lats, lons = catalog()
    best = np.full(len(places), np.inf)
    hour = np.zeros(len(places))
    for i, (a, b) in enumerate(zip(path, path[1:])):
        scale = 111.195 * np.cos(np.radians((a["lat"] + b["lat"]) / 2))
        dx = ((b["lon"] - a["lon"] + 180) % 360 - 180) * scale
        dy = (b["lat"] - a["lat"]) * 111.195
        x = ((lons - a["lon"] + 180) % 360 - 180) * scale
        y = (lats - a["lat"]) * 111.195
        u = np.clip((x * dx + y * dy) / max(dx * dx + dy * dy, 1e-12), 0, 1)
        d = np.hypot(x - u * dx, y - u * dy)
        closer = d < best
        hour[closer] = i + u[closer]
        best = np.minimum(best, d)
    return [
        dict(
            name=places[j]["name"],
            country=places[j]["country"],
            lat=places[j]["lat"],
            lon=places[j]["lon"],
            km=round(float(best[j]), 1),
            hour=round(float(hour[j]), 1),
        )
        for j in sorted(np.where(best <= 25)[0], key=lambda j: (hour[j], best[j]))[:20]
    ]
