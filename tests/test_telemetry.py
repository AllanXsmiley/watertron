import pytest
from fastapi.testclient import TestClient
import app.main as main_module
import app.db as db
from app.main import app
import sqlite3

@pytest.fixture()
def client(tmp_path, monkeypatch):
    #Point app.db to a fresh temporary SQlite file for each test
    test_db = tmp_path / "watertron_test.db"
    monkeypatch.setattr(db, "DB_PATH", str(test_db))

    #Using TestClient as a context manager runs FastAPIs lifespan(DB init)
    with TestClient(app) as test_client:
        yield test_client

def sample_payload(event_id: str = "evt-001", liters_delta:  float = 12.5) -> dict:
    return {
        "device_id": "tank-01",
        "profile": "domestic",
        "source_type": "iot_sensor",
        "recorded_at": "2026-12-22T12:00:00Z",
        "liters_delta": liters_delta,
        "flow_lpm": 4.2,
        "event_id": event_id,
    }

def test_ingest_accepts_new_event(client):
    payload = sample_payload(event_id ="evt-100", liters_delta=15.75)

    resp = client.post("/v1/telemetry", json=payload)
    
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] =="accepted"
    assert body["liters_delta"] == 15.75

def test_ingest_marks_duplicate_and_preserves_liters_delta(client):
    payload = sample_payload(event_id="evt-200", liters_delta = 25.0)

    first = client.post("/v1/telemetry", json=payload)
    second = client.post("/v1/telemetry", json=payload)

    assert first.status_code == 200
    assert first.json()["status"] == "accepted"
    assert first.json()["liters_delta"] == 25.0

    assert second.status_code == 200
    assert second.json()["status"] == "duplicate"
    assert second.json()["liters_delta"] == 25.0



def test_ingest_rejects_missing_liters_delta(client):
    bad_payload = sample_payload()
    del bad_payload["liters_delta"]

    resp = client.post("/v1/telemetry", json=bad_payload)

    assert resp.status_code == 422


def test_get_telemetry_returns_stored_events_without_duplicating(client):
    payload = sample_payload(event_id="evt-300", liters_delta=9.5)
    client.post("/v1/telemetry", json=payload)
    client.post("/v1/telemetry", json=payload)

    resp = client.get("/v1/telemetry", params={"device_id": "tank-01"})
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
    assert len(body) == 1
    assert body[0]["event_id"] == "evt-300"
    assert body[0]["liters_delta"] == 9.5

def test_get_telemetry_filters_by_device_id(client):
    tank_01 = sample_payload(event_id="evt-401", liters_delta=5.0)
    tank_01["device_id"] = "tank-01"

    tank_02 = sample_payload(event_id="evt-402", liters_delta=12.0)
    tank_02["device_id"] = "tank-02"

    client.post("/v1/telemetry", json=tank_01)
    client.post("/v1/telemetry", json=tank_02)

    resp = client.get("/v1/telemetry", params={"device_id": "tank-01"})
    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 1
    assert body[0]["device_id"] == "tank-01"
    assert body[0]["event_id"] == "evt-401"

def test_get_telemetry_unknown_device_id_returns_empty_list(client):
    payload = sample_payload(event_id="evt-501", liters_delta=3.0)
    client.post("/v1/telemetry", json=payload)

    resp = client.get("/v1/telemetry", params={"device_id": "does-not-exist"})
    assert resp.status_code == 200
    assert resp.json() == []

@pytest.mark.parametrize("bad_limit", [0, -1, 501, 9999])
def test_get_telemetry_rejects_invalid_limit(client, bad_limit):
    resp = client.get("/v1/telemetry", params={"limit": bad_limit})
    assert resp.status_code == 422

def test_health_endpoint_returns_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

def test_telemetry_summary_excludes_duplicates_and_filters_device(client):
    tank_01_a = sample_payload(event_id="evt-601", liters_delta=5.0)
    tank_01_a["device_id"] = "tank-01"

    tank_01_b = sample_payload(event_id="evt-602", liters_delta=7.5)
    tank_01_b["device_id"] = "tank-01"

    tank_02 = sample_payload(event_id="603", liters_delta=100.0)
    tank_02["device_id"] = "tank-02"

    client.post("/v1/telemetry", json=tank_01_a)
    client.post("/v1/telemetry", json=tank_01_a)
    client.post("/v1/telemetry", json=tank_01_b)
    client.post("/v1/telemetry", json=tank_02)

    resp = client.get("/v1/telemetry/summary", params={"device_id": "tank-01"})
    assert resp.status_code == 200
    assert resp.json() == {
        "device_id": "tank-01",
        "event_count": 2,
        "total_liters": 12.5
    }

def test_get_summary_empty_database(client):
    resp = client.get("/v1/telemetry/summary")
    assert resp.status_code == 200
    assert resp.json() == {
        "device_id": None,
        "event_count": 0,
        "total_liters": 0.0,
    }

def test_health_returns_503_when_sqlite_fails(client, monkeypatch):
    def broken_db_health():
        raise sqlite3.Error("database is locked")

        monkeypatch.setattr(main_module, "check_db_health", broken_db_health)

        resp = client.get("/health")
        assert resp.status_code == 503
        assert resp.json() == {"detail": "database unavailable"}