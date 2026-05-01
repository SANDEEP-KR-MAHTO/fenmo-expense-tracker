"""End-to-end tests for /api/v1/expenses."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal


def _payload(**overrides):
    base = {
        "amount": "199.50",
        "category": "Food",
        "description": "Lunch with team",
        "date": date.today().isoformat(),
    }
    base.update(overrides)
    return base


# -- create ------------------------------------------------------------------


def test_create_expense_success(client):
    r = client.post("/api/v1/expenses", json=_payload())
    assert r.status_code == 201
    body = r.json()
    assert Decimal(body["amount"]) == Decimal("199.50")
    assert body["category"] == "Food"
    assert body["description"] == "Lunch with team"
    assert "id" in body and "created_at" in body


def test_create_rejects_negative_amount(client):
    r = client.post("/api/v1/expenses", json=_payload(amount="-1.00"))
    assert r.status_code == 422


def test_create_rejects_zero_amount(client):
    r = client.post("/api/v1/expenses", json=_payload(amount="0.00"))
    assert r.status_code == 422


def test_create_rejects_blank_description(client):
    r = client.post("/api/v1/expenses", json=_payload(description="   "))
    assert r.status_code == 422


def test_create_rejects_future_date(client):
    future = (date.today() + timedelta(days=1)).isoformat()
    r = client.post("/api/v1/expenses", json=_payload(date=future))
    assert r.status_code == 422


def test_create_rejects_more_than_two_decimals(client):
    r = client.post("/api/v1/expenses", json=_payload(amount="1.234"))
    assert r.status_code == 422


def test_create_trims_whitespace(client):
    r = client.post(
        "/api/v1/expenses",
        json=_payload(category="  Food  ", description="  Latte  "),
    )
    assert r.status_code == 201
    body = r.json()
    assert body["category"] == "Food"
    assert body["description"] == "Latte"


# -- list / filter / sort ----------------------------------------------------


def test_list_filter_sort_and_total(client):
    client.post("/api/v1/expenses", json=_payload(amount="10.00", category="Food", description="A", date="2026-04-01"))
    client.post("/api/v1/expenses", json=_payload(amount="20.50", category="Travel", description="B", date="2026-04-15"))
    client.post("/api/v1/expenses", json=_payload(amount="30.25", category="Food", description="C", date="2026-04-10"))

    r = client.get("/api/v1/expenses", params={"sort": "date_desc"})
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 3
    assert Decimal(body["total"]) == Decimal("60.75")
    dates = [item["date"] for item in body["items"]]
    assert dates == sorted(dates, reverse=True)

    r = client.get("/api/v1/expenses", params={"category": "Food"})
    body = r.json()
    assert body["count"] == 2
    assert Decimal(body["total"]) == Decimal("40.25")


def test_list_empty(client):
    r = client.get("/api/v1/expenses")
    body = r.json()
    assert body["count"] == 0
    assert Decimal(body["total"]) == Decimal("0.00")
    assert body["items"] == []


# -- health ------------------------------------------------------------------


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
