from datetime import date
from pydantic import AwareDatetime, BaseModel
from .models import Place, Fire, Reading, Action, Hour, Health, Scenario


class AuditReading(Reading):
    normalized: float | None
    flags: list[str]
    note: str
    accepted: bool


class Truth(BaseModel):
    calibrated_regional: float | None = None
    value: float | None
    kind: str
    valid_at: AwareDatetime | None
    count: int
    interval: list[float]
    audit: list[AuditReading]
    regional: float | None
    model_valid_at: AwareDatetime | None
    confidence: dict[str, str]


class Event(Place):
    at: AwareDatetime
    value: float
    baseline: float
    excess: float
    n: int
    station: str


class Point(Place):
    at: AwareDatetime
    speed: float | None = None
    direction: float | None = None


class Evidence(Fire):
    gap_km: float
    supported: bool
    reason: str


class Settlement(Place):
    name: str
    country: str
    km: float
    hour: float


class Transport(BaseModel):
    communities: list[Settlement] = []
    paths: list[list[Point]]
    evidence: list[Evidence]
    status: str


class Match(BaseModel):
    station_count: int
    ground_difference: float | None
    fire_difference: int | None
    day: date
    distance: float
    difference: float
    hour: Hour


class Comparison(BaseModel):
    days: list[str]
    n: int
    matches: list[Match]
    target: Hour | None
    method: str


class Selected(BaseModel):
    name: str
    level: int
    cost: int
    hours: int
    kg: float
    low: float
    high: float
    activity: float
    unit: str


class Cure(BaseModel):
    selected: list[Selected]
    cost: int
    hours: int
    kg: float
    low: float
    high: float
    status: str
    assumption: str


class Mission(BaseModel):
    planning_inputs: dict | None = None
    plan: Cure | None = None
    baseline_at: str | None = None
    baseline_ground: float | None = None
    baseline_sites: list[str] = []
    key: str
    title: str
    objective: str
    organizer: str
    evidence: str


class AQI(BaseModel):
    category: str | None = None
    station: str
    subindices: dict[str, int]
    aqi: int | None
    reason: str


class Metrics(BaseModel):
    n: int
    mae: float | None
    rmse: float | None
    status: str
    calibration: dict | None


class Report(BaseModel):
    replay_at: AwareDatetime | None = None
    mode: str
    place: Place
    at: AwareDatetime
    computed_at: AwareDatetime
    providers: list[Health]
    truth: Truth
    event: Event | None
    rewind: Transport
    shadow: Transport
    parallel: Comparison
    cure: Cure
    actions: list[Action]
    missions: list[Mission]
    history: list[Hour]
    current: Hour | None
    fires: list[Fire]
    aqi: list[AQI]
    accuracy: Metrics


class Session(BaseModel):
    replay_at: AwareDatetime | None = None
    session: str
    scenario: Scenario
