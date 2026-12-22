import json
from datetime import timedelta
from backend.app import science
from backend.app.hysplit import jobs
from backend.app.models import Controls
from backend.app.tutorial import simulate, scenario


def test_offline_catalog_and_daily_coverage():
    ds = simulate(scenario("parallel"))
    match = science.parallel(ds, Controls(comparison_period="day"))
    assert len(match["days"]) >= 12 and match["matches"]
    assert match["matches"][0]["station_count"] == 2
    result = science.transport(ds, Controls(hours=12), None)
    assert result["communities"] and all(x["km"] <= 25 for x in result["communities"])


def test_co_located_contradictory_copies_are_withheld():
    ds = simulate(scenario("conflict"))
    for r in ds.readings:
        if r.source == "Mirror 1" and r.observed_at == ds.at:
            r.value = 150
    t = science.truth(ds, [])
    assert t["count"] == 2 and t["value"] == 89
    assert any("Contradictory co-located copies" in r["flags"] for r in t["audit"])


def test_imported_hysplit_only_matches_authorized_live_origin(monkeypatch, tmp_path):
    monkeypatch.setenv("HYSPLIT_JOB_DIR", str(tmp_path))
    ds = simulate(scenario("shadow"))
    o = {**ds.place.model_dump(), "at": ds.at.isoformat()}
    end = {
        "lat": ds.place.lat + 0.01,
        "lon": ds.place.lon,
        "at": (ds.at + timedelta(hours=1)).isoformat(),
    }
    manifest = dict(
        id="fixture",
        status="completed",
        direction="forward",
        start=o,
        computed_at=ds.at.isoformat(),
        model_version="test export",
        meteorology="synthetic contract fixture",
        provenance="test fixture only",
        path=[o, end],
    )
    (tmp_path / "fixture.json").write_text(json.dumps(manifest), encoding="utf8")
    assert len(jobs()) == 1
    assert len(science.transport(ds, Controls(), None)["paths"]) == 3
    ds.mode = "live"
    result = science.transport(ds, Controls(), None)
    assert len(result["paths"]) == 1 and "HYSPLIT" in result["status"]
    assert len(science.transport(ds, Controls(direction_delta=15), None)["paths"]) == 3
    manifest["path"][1]["at"] = o["at"]
    (tmp_path / "fixture.json").write_text(json.dumps(manifest), encoding="utf8")
    assert not jobs()
