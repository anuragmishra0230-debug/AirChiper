import pytest
from sqlalchemy import create_engine
from backend.app import db
from backend.app.main import reports, saved, sessions, windows, active


@pytest.fixture(autouse=True)
def isolated_store(monkeypatch, tmp_path):
    engine = create_engine("sqlite:///" + str(tmp_path / "test.db"))
    db.meta.create_all(engine)
    monkeypatch.setattr(db, "engine", engine)
    for cache in (reports, saved, sessions, windows, active):
        cache.clear()
    yield
    engine.dispose()
