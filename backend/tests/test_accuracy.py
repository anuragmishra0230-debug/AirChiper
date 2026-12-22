from datetime import timedelta
from sqlalchemy import select, func
from backend.app import archive, db
from backend.app.models import Dataset, Health, Hour, Place, Reading, now


def test_forecast_evaluation_skips_future_issue_and_learns_only_on_past_hours():
    # Test database receives a synthetic contract fixture standing in for provider output.
    valid = now().replace(minute=0, second=0, microsecond=0) - timedelta(days=5)
    p = Place(lat=20, lon=70)
    issue = valid - timedelta(hours=2)
    ds = Dataset(
        mode="live",
        at=issue,
        place=p,
        providers=[
            Health(
                source="CAMS", status="available", detail="Fixture", retrieved_at=issue
            )
        ],
    )
    ds.hours = [
        Hour(valid_at=valid + timedelta(hours=i), pm25=30 + i % 3) for i in range(41)
    ]
    db.persist(ds)
    ds.at = valid + timedelta(hours=42)
    ds.providers.append(
        Health(
            source="OpenAQ", status="available", detail="Fixture", retrieved_at=ds.at
        )
    )
    ds.readings = [
        Reading(
            **p.model_dump(),
            source="OpenAQ",
            origin="A",
            station="A",
            pollutant="pm25",
            unit="µg/m³",
            value=(ds.hours[i - 1].pm25 + ds.hours[i].pm25) / 2 - 5,
            minutes=60,
            observed_at=ds.hours[i].valid_at,
            retrieved_at=ds.at,
            record_id=f"A/{i}",
        )
        for i in range(1, 41)
    ]
    db.persist(ds)
    db.persist(ds)
    result = db.accuracy(db.region(p))
    assert result["n"] == 40 and result["mae"] == 5 and result["rmse"] == 5
    assert (
        result["calibration"]["train"] == 32
        and result["calibration"]["adjusted_mae"] == 0
    )
    with db.engine.connect() as c:
        assert c.scalar(select(func.count()).select_from(db.calibrations)) == 1
    snapshots = archive.list_snapshots(p)
    assert (
        len(snapshots) == 2 and archive.restore(snapshots[0]["id"]).mode == "tutorial"
    )


def test_no_eligible_match_for_forecast_issued_during_observed_hour():
    at = now().replace(minute=0, second=0, microsecond=0)
    p = Place(lat=20, lon=70)
    issue = at - timedelta(minutes=10)
    ds = Dataset(
        mode="live",
        at=at,
        place=p,
        providers=[
            Health(
                source="CAMS", status="available", detail="Fixture", retrieved_at=issue
            ),
            Health(source="OpenAQ", status="available", detail="Fixture"),
        ],
        hours=[Hour(valid_at=at, pm25=7)],
        readings=[
            Reading(
                **p.model_dump(),
                source="OpenAQ",
                station="A",
                origin="A",
                pollutant="pm25",
                unit="µg/m³",
                value=7,
                minutes=60,
                observed_at=at,
                retrieved_at=at,
            )
        ],
    )
    db.persist(ds)
    assert db.accuracy(db.region(p))["n"] == 0
