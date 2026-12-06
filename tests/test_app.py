"""Tests for Medifolio. DB_PATH is set to a tmp file BEFORE any request."""

import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path):
    os.environ["DB_PATH"] = str(tmp_path / "test.db")
    from src.main import app

    with TestClient(app) as c:
        yield c
    os.environ.pop("DB_PATH", None)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_root_has_disclaimer(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "NOT medical advice" in r.json()["disclaimer"]


def test_create_and_get_medicine(client):
    r = client.post(
        "/medicines",
        json={
            "name": "Cetirizine 10mg",
            "category": "Antihistamine",
            "stock": 50,
            "price_bdt": 2.50,
            "expiry_date": "2027-08-31",
            "batch": "CET-001",
        },
    )
    assert r.status_code == 201
    created = r.json()
    assert created["name"] == "Cetirizine 10mg"
    assert created["stock"] == 50

    r = client.get(f"/medicines/{created['id']}")
    assert r.status_code == 200
    assert r.json()["batch"] == "CET-001"

    r = client.get("/medicines/99999")
    assert r.status_code == 404


def test_expiry_alerts_include_amoxicillin(client):
    r = client.get("/expiry-alerts?within_days=90")
    assert r.status_code == 200
    names = [m["name"] for m in r.json()]
    assert "Amoxicillin 250mg" in names
    amox = next(m for m in r.json() if m["name"] == "Amoxicillin 250mg")
    assert "days_left" in amox
    # Sorted by expiry date.
    expiries = [m["expiry_date"] for m in r.json()]
    assert expiries == sorted(expiries)


def test_check_interactions_warfarin_aspirin_high(client):
    r = client.post(
        "/check-interactions", json={"medicines": ["Warfarin", "Aspirin"]}
    )
    assert r.status_code == 200
    data = r.json()
    assert data["risk_level"] == "high"
    assert any(
        p["risk"] == "high" and set(p["medicines"]) == {"warfarin", "aspirin"}
        for p in data["matched_pairs"]
    )
    assert "NOT medical advice" in data["disclaimer"]


def test_check_interactions_unknown_pair(client):
    r = client.post(
        "/check-interactions", json={"medicines": ["Warfarin", "Vitamin C"]}
    )
    assert r.status_code == 200
    assert r.json()["risk_level"] == "unknown"


def test_refills_include_metformin_and_post_refill_increases_stock(client):
    r = client.get("/refills")
    assert r.status_code == 200
    names = [m["name"] for m in r.json()]
    assert "Metformin 500mg" in names
    met = next(m for m in r.json() if m["name"] == "Metformin 500mg")
    assert met["stock"] == 8
    assert met["low_stock"] is True

    r = client.post(
        "/refills", json={"medicine_id": met["id"], "quantity": 20}
    )
    assert r.status_code == 200
    assert r.json()["stock"] == 28


def test_invalid_medicine_rejected(client):
    # Negative stock, negative price, missing fields.
    r = client.post(
        "/medicines",
        json={
            "name": "Bad Med",
            "category": "Test",
            "stock": -5,
            "price_bdt": -1,
            "expiry_date": "2027-01-01",
            "batch": "BAD-001",
        },
    )
    assert r.status_code == 422

    r = client.post("/medicines", json={"name": "Incomplete"})
    assert r.status_code == 422

    # Refill of a non-existent medicine.
    r = client.post("/refills", json={"medicine_id": 99999, "quantity": 5})
    assert r.status_code == 404
