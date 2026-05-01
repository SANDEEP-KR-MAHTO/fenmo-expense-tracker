"""Tests for the Idempotency-Key behaviour on POST /expenses.

These are the most important tests in the project: they prove that retries
from flaky networks or accidental double-clicks do not create duplicates.
"""
from __future__ import annotations

from datetime import date


def _payload():
    return {
        "amount": "100.00",
        "category": "Food",
        "description": "Coffee",
        "date": date.today().isoformat(),
    }


def test_same_idempotency_key_returns_same_row_and_does_not_duplicate(client):
    headers = {"Idempotency-Key": "abc-123"}

    r1 = client.post("/api/v1/expenses", json=_payload(), headers=headers)
    assert r1.status_code == 201
    r2 = client.post("/api/v1/expenses", json=_payload(), headers=headers)
    assert r2.status_code == 200  # replayed, not created

    assert r1.json()["id"] == r2.json()["id"]

    listed = client.get("/api/v1/expenses").json()
    assert listed["count"] == 1


def test_different_idempotency_keys_create_distinct_rows(client):
    p = _payload()
    r1 = client.post("/api/v1/expenses", json=p, headers={"Idempotency-Key": "k1"})
    r2 = client.post("/api/v1/expenses", json=p, headers={"Idempotency-Key": "k2"})
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] != r2.json()["id"]


def test_no_idempotency_key_creates_each_time(client):
    p = _payload()
    r1 = client.post("/api/v1/expenses", json=p)
    r2 = client.post("/api/v1/expenses", json=p)
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] != r2.json()["id"]


def test_replay_returns_original_amount_even_if_body_changes(client):
    """Idempotency semantics: same key = same operation regardless of body."""
    headers = {"Idempotency-Key": "stable-key"}
    p1 = _payload()
    r1 = client.post("/api/v1/expenses", json=p1, headers=headers)
    assert r1.status_code == 201

    # Same key, different body. Must return the original record.
    p2 = {**p1, "amount": "999.99", "description": "Different"}
    r2 = client.post("/api/v1/expenses", json=p2, headers=headers)
    assert r2.status_code == 200
    assert r2.json()["id"] == r1.json()["id"]
    assert r2.json()["amount"] == r1.json()["amount"]
