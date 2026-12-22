from datetime import timedelta
from copy import deepcopy
from pytest import approx
from backend.app.models import Controls, Place
from backend.app import science
from backend.app.aqi import station_aqi, index
from backend.app.tutorial import assumptions, scenario, simulate, PRESETS
from backend.app.report import report


def data(k="spike"):
    return simulate(scenario(k))


def test_republished_votes():
    t = science.truth(data("conflict"), [])
    assert t["count"] == 3 and t["value"] == 89
    assert sum("Republished station" in x["flags"] for x in t["audit"]) == 4


def test_source_exclusion():
    ds = data("conflict")
    t = science.truth(ds, ["Monitor B", "Monitor C"])
    assert t["value"] == 67 and t["count"] == 1


def test_disagreement():
    assert (
        science.truth(data("conflict"), [])["confidence"]["quality"]
        == "Stations disagree"
    )


def test_old_station_fetch_does_not_renew_observation():
    s = scenario("spike")
    s.stale = 6
    t = science.truth(simulate(s), [])
    assert t["count"] == 0 and all(
        "Future or stale observation" in r["flags"] for r in t["audit"]
    )


def test_unknown_windows_and_units():
    ds = data()
    for r in ds.readings:
        if r.station == "Station A":
            r.minutes = None
        else:
            r.unit = "ppm"
    t = science.truth(ds, [])
    assert t["count"] == 0
    assert len({f for r in t["audit"] for f in r["flags"]}) >= 2


def test_zero_station_and_missing_model():
    ds = data("village")
    assert science.truth(ds, [])["kind"] == "Regional model estimate"
    assert science.truth(ds, ["CAMS"])["value"] is None


def test_historical_anomaly_without_future_leakage():
    ds = data()
    event = science.anomaly(ds, science.truth(ds, []))
    assert event["n"] == 14 and event["excess"] > 10
    ds.readings = [r for r in ds.readings if r.observed_at >= ds.at - timedelta(days=2)]
    assert science.anomaly(ds, science.truth(ds, [])) is None


def test_backward_known_wind():
    s = scenario("upwind")
    s.direction = 90
    s.speed = 2
    ds = simulate(s)
    ev = science.anomaly(ds, science.truth(ds, []))
    p = science.transport(ds, Controls(hours=2), ev, True)["paths"][1]
    assert p[2]["lon"] > p[0]["lon"]
    assert science.distance(
        Place(**{k: p[0][k] for k in ("lat", "lon")}),
        Place(**{k: p[2][k] for k in ("lat", "lon")}),
    ) == approx(14.4, rel=0.002)
    assert p[-1]["at"] == p[0]["at"] - timedelta(hours=2)


def test_fire_time_space_evidence():
    for k, expected in [("upwind", True), ("false", False)]:
        ds = data(k)
        ev = science.anomaly(ds, science.truth(ds, []))
        assert (
            science.transport(ds, Controls(), ev, True)["evidence"][0]["supported"]
            is expected
        )
    ds = data("upwind")
    ds.fires[0].lon += 4
    assert not science.transport(
        ds, Controls(), science.anomaly(ds, science.truth(ds, [])), True
    )["evidence"][0]["supported"]


def test_changed_wind_changes_shadow():
    s = scenario("shadow")
    s.direction = 90
    left = science.transport(simulate(s), Controls(), None)["paths"][1][-1]["lon"]
    s.direction = 270
    right = science.transport(simulate(s), Controls(), None)["paths"][1][-1]["lon"]
    assert left < s.lon < right


def test_zero_wind_and_missing_hour():
    s = scenario("shadow")
    s.speed = 0
    ds = simulate(s)
    ds.hours = [h for h in ds.hours if h.valid_at != ds.at + timedelta(hours=2)]
    p = science.transport(ds, Controls(), None)["paths"][1]
    assert len(p) == 3 and p[-1]["lat"] == approx(s.lat)


def test_matching_known_same_weather():
    ds = data("parallel")
    target = next(h for h in ds.hours if h.valid_at == ds.at)
    clone = deepcopy(target)
    clone.valid_at -= timedelta(days=1)
    clone.pm25 -= 20
    ds.hours = [h for h in ds.hours if h.valid_at != clone.valid_at] + [clone]
    result = science.parallel(ds, Controls())
    assert (
        result["matches"][0]["day"] == clone.valid_at.date()
        and result["matches"][0]["difference"] == 20
    )
    assert result["n"] == 14
    ds.hours = ds.hours[-3:]
    assert not science.parallel(ds, Controls())["matches"]


def test_solver_budget_and_capacity():
    a = assumptions()
    for b, h in [(0, 80), (1000, 80), (50000, 80), (120000, 200), (120000, 0)]:
        r = science.optimize(a, b, h)
        assert r["cost"] <= b and r["hours"] <= h and r["status"] == "OPTIMAL"
        if b == 0 or h == 0:
            assert not r["selected"]
    assert science.optimize(a, 50000, 80)["kg"] > science.optimize(a, 1000, 80)["kg"]


def test_aqi_eligible_and_missing():
    assert index("pm25", 45) == 75
    ds = data()
    assert all(row["aqi"] is not None for row in station_aqi(ds, []))
    ds.readings = [r for r in ds.readings if r.pollutant == "pm25"]
    assert all(row["aqi"] is None for row in station_aqi(ds, []))


def test_all_nine_offline_scenarios():
    assert len(PRESETS) == 9
    for k in PRESETS:
        r = report(data(k), Controls())
        assert r["mode"] == "tutorial" and r["cure"]["status"] == "OPTIMAL"
