import os

os.environ["CALLTIME_OFFLINE"] = "1"

import pytest
from fastapi.testclient import TestClient

import main  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as c:
        yield c


def test_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json()["ok"] is True


def test_dashboard_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "CallTime" in r.text and "Stripboard" in r.text


def test_stripboard(client):
    r = client.get("/api/stripboard")
    assert r.status_code == 200
    body = r.json()
    assert body["title"] == "Harbor Run"
    assert len(body["days"]) >= 7


def test_callsheet_roundtrip(client):
    r = client.get("/api/callsheet/2026-09-08")
    assert r.status_code == 200
    assert "CALL SHEET" in r.json()["callsheet"]


def test_callsheet_404(client):
    r = client.get("/api/callsheet/2030-01-01")
    assert r.status_code == 404


def test_manual_report_and_replan_flow(client):
    client.post("/api/reset")
    r = client.post("/api/report", json={
        "disruption_type": "WEATHER",
        "on_date": "2026-09-08",
        "detail": "Test storm at Pier 9",
        "location_id": "L1",
    })
    assert r.status_code == 200
    assert r.json()["days_now_broken"] == ["2026-09-08"]

    opts = client.get("/api/replan-options").json()["options"]
    assert opts and "Swap" in opts[0]["label"]

    applied = client.post(f"/api/apply/{opts[0]['option_id']}").json()
    assert applied["applied"] is True and applied["hard_violations"] == []


def test_state_persists_and_resets(client):
    import importlib

    from calltime_agent import tools

    client.post("/api/reset")
    client.post("/api/report", json={
        "disruption_type": "CAST", "on_date": "2026-09-10",
        "detail": "Sick call", "cast_id": "1",
    })
    assert tools._STATE_PATH.exists()

    # Simulate a process restart: reload the module, state must survive
    importlib.reload(tools)
    listed = tools.list_disruptions()
    assert listed["disruptions"] and listed["disruptions"][0]["detail"] == "Sick call"

    r = client.post("/api/reset")
    assert r.json()["reset"] is True
    assert not tools._STATE_PATH.exists()
    assert client.get("/api/disruptions").json()["disruptions"] == []


def test_bad_report_rejected(client):
    r = client.post("/api/report", json={
        "disruption_type": "NONSENSE", "on_date": "2026-09-08", "detail": "x",
    })
    assert r.status_code == 400
