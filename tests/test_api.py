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
