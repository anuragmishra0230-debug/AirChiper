from backend.app.aqi import index, station_aqi
from backend.app.tutorial import simulate, scenario


def test_ozone_upper_hour_and_open_severe():
    ds = simulate(scenario("spike"))
    for r in ds.readings:
        if r.pollutant == "o3" and r.observed_at == ds.at:
            r.value = 748
    assert all(a["aqi"] == 400 for a in station_aqi(ds, []))
    for r in ds.readings:
        if r.pollutant == "o3" and r.observed_at == ds.at:
            r.value = 750
    assert all(
        a["category"] == "Severe" and a["aqi"] is None for a in station_aqi(ds, [])
    )


def test_nh3_pb_breakpoints():
    assert index("nh3", 400) == 100 and index("pb", 1) == 100
