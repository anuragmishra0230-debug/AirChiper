"""Read operator-authorized HYSPLIT job manifests from a read-only exchange directory."""

import os
from pathlib import Path as FilePath
from typing import Literal
from pydantic import AwareDatetime, Field, ValidationError, model_validator
from .models import Model, Place
from .science import distance


class Endpoint(Place):
    at: AwareDatetime
    height_m: float | None = None


class Job(Model):
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    status: Literal["pending", "running", "failed", "restricted", "completed"]
    direction: Literal["forward", "backward"]
    start: Endpoint
    model_version: str = Field(min_length=1, max_length=100)
    meteorology: str = Field(min_length=1, max_length=240)
    provenance: str = Field(min_length=1, max_length=500)
    computed_at: AwareDatetime
    path: list[Endpoint] = Field(default_factory=list, max_length=241)

    @model_validator(mode="after")
    def chronological(self):
        if self.status != "completed":
            return self
        if (
            len(self.path) < 2
            or self.path[0].at != self.start.at
            or distance(self.start, self.path[0]) > 1
        ):
            raise ValueError("Trajectory start mismatch")
        step = 1 if self.direction == "forward" else -1
        if any(
            (b.at - a.at).total_seconds() != step * 3600
            for a, b in zip(self.path, self.path[1:])
        ):
            raise ValueError("Export hourly endpoints in trajectory order")
        return self


def jobs():
    root = os.getenv("HYSPLIT_JOB_DIR")
    if not root:
        return []
    try:
        files = sorted(
            FilePath(root).glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True
        )[:100]
    except OSError:
        return []
    results = []
    for f in files:
        try:
            if not f.is_symlink() and f.stat().st_size <= 256000:
                job = Job.model_validate_json(f.read_bytes())
                if job.id == f.stem:
                    results.append(job)
        except (ValidationError, ValueError, OSError):
            continue
    return results


def match(ds, controls, event, back):
    if ds.mode != "live" or controls.direction_delta or (back and not event):
        return None
    start = event["at"] if back else ds.at
    start = start.replace(minute=0, second=0, microsecond=0)
    place = Place(lat=event["lat"], lon=event["lon"]) if back else ds.place
    for j in jobs():
        if (
            j.status == "completed"
            and j.direction == ("backward" if back else "forward")
            and j.start.at == start
            and distance(place, j.start) <= 2
        ):
            pts = [p.model_dump() for p in j.path[: controls.hours + 1]]
            return (
                [pts],
                f"Operator-supplied HYSPLIT {j.model_version} · job {j.id} · meteorology {j.meteorology} · {j.provenance}",
            )
    return None
