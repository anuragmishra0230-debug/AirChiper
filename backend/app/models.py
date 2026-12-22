from datetime import datetime, timezone
from typing import Literal
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


def now():
    return datetime.now(timezone.utc)


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Place(Model):
    lat: float = Field(ge=-89, le=89)
    lon: float = Field(ge=-180, le=180)


class Reading(Place):
    source: str
    station: str
    origin: str
    operator: str | None = None
    origin_id: str | None = None
    pollutant: str
    value: float | None
    unit: str
    minutes: int | None = None
    observed_at: AwareDatetime | None = None
    reported_at: AwareDatetime | None = None
    retrieved_at: AwareDatetime
    record_id: str = ""


class Hour(Model):
    valid_at: AwareDatetime
    pm25: float | None = None
    pm10: float | None = None
    no2: float | None = None
    so2: float | None = None
    co: float | None = None
    o3: float | None = None
    speed: float | None = None
    direction: float | None = None
    temp: float | None = None
    rh: float | None = None
    rain: float | None = None


class Fire(Place):
    acquired_at: AwareDatetime
    sensor: str
    confidence: str


class Health(Model):
    source: str
    status: str
    detail: str
    retrieved_at: AwareDatetime | None = None
    model: str | None = None
    resolution: str | None = None
    initialized_at: AwareDatetime | None = None
    grid: Place | None = None


class Dataset(Model):
    place: Place
    at: AwareDatetime
    mode: Literal["live", "tutorial"]
    readings: list[Reading] = []
    hours: list[Hour] = []
    fires: list[Fire] = []
    providers: list[Health] = []


class Action(Model):
    name: str = Field(min_length=1, max_length=100)
    unit: str = Field(min_length=1, max_length=50)
    activity: float = Field(ge=0, le=1e6)
    factor: float = Field(ge=0, le=100)
    cost: int = Field(ge=1, le=1000000)
    hours: int = Field(ge=1, le=1000)
    enabled: bool = True
    intensity: int = Field(default=100, ge=0, le=100)
    uncertainty: float = Field(default=0.3, ge=0, le=1)


class Controls(Model):
    excluded: list[str] = Field(default_factory=list, max_length=24)
    hours: int = Field(default=12, ge=1, le=48)
    direction_delta: float = Field(default=0, ge=-45, le=45)
    target_day: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    comparison_period: Literal["hour", "day"] = "hour"
    wind_weight: float = Field(default=1, ge=0, le=5)
    budget: int = Field(default=50000, ge=0, le=10000000)
    capacity: int = Field(default=80, ge=0, le=10000)
    actions: list[Action] | None = Field(default=None, max_length=8)


class Scenario(Place):
    lat: float = Field(default=28.61, ge=-89, le=89)
    lon: float = Field(default=77.21, ge=-180, le=180)
    preset: Literal[
        "spike",
        "upwind",
        "false",
        "conflict",
        "village",
        "shadow",
        "parallel",
        "cure",
        "community",
    ] = "spike"
    at: AwareDatetime = datetime(2025, 11, 12, 12, tzinfo=timezone.utc)
    pm25: float = Field(default=84, ge=0, le=1500)
    pm10: float = Field(default=147, ge=0, le=2000)
    no2: float = Field(default=38, ge=0, le=1000)
    so2: float = Field(default=12, ge=0, le=1000)
    co: float = Field(default=400, ge=0, le=10000)
    o3: float = Field(default=30, ge=0, le=1000)
    stale: int = Field(default=0, ge=0, le=120)
    stations: bool = True
    disagreement: float = Field(default=4, ge=0, le=500)
    speed: float = Field(default=3, ge=0, le=30)
    direction: float = Field(default=290, ge=0, le=360)
    rain: float = Field(default=0, ge=0, le=50)
    rh: float = Field(default=58, ge=0, le=100)
    spike: float = Field(default=32, ge=0, le=500)
    fire_enabled: bool = True
    fire_lat: float | None = Field(default=None, ge=-89, le=89)
    fire_lon: float | None = Field(default=None, ge=-180, le=180)
    fire_age: int = Field(default=3, ge=-48, le=48)

    @model_validator(mode="after")
    def coordinates_together(self):
        if (self.fire_lat is None) != (self.fire_lon is None):
            raise ValueError("Both fire coordinates are required")
        return self


class Request(Model):
    place: Place | None = None
    session: str | None = Field(default=None, min_length=24, max_length=100)
    controls: Controls = Controls()

    @model_validator(mode="after")
    def scope(self):
        if (self.place is None) == (self.session is None):
            raise ValueError("Specify exactly one live location or tutorial session")
        return self
