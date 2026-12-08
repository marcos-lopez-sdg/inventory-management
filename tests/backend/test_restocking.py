"""Tests for the restocking endpoints."""
import pytest

import mock_data


@pytest.fixture(autouse=True)
def clear_submitted_orders():
    mock_data.submitted_orders.clear()
    yield
    mock_data.submitted_orders.clear()


def recs(client, budget):
    return client.get(f"/api/restocking/recommendations?budget={budget}").json()


def test_zero_budget_returns_nothing(client):
    data = recs(client, 0)
    assert data["items"] == []
    assert data["remaining_budget"] == 0


def test_large_budget_covers_every_shortfall(client):
    data = recs(client, 10_000_000)
    assert data["items"]
    assert all(i["recommended_qty"] == i["shortfall"] for i in data["items"])


def test_budget_respected_and_ranked_by_priority(client):
    data = recs(client, 5000)
    assert data["total_cost"] <= 5000
    assert data["total_cost"] + data["remaining_budget"] == pytest.approx(5000)
    assert [i["priority"] for i in data["items"]] == sorted(i["priority"] for i in data["items"])


def test_place_order_and_list(client):
    item = recs(client, 10_000_000)["items"][0]
    body = {"items": [{"sku": item["sku"], "quantity": 2}], "budget": 10_000_000}
    response = client.post("/api/restocking/orders", json=body)
    assert response.status_code == 201
    order = response.json()
    assert order["lead_time_days"] == item["lead_time_days"]
    assert order["total_cost"] == pytest.approx(2 * item["unit_cost"])

    listed = client.get("/api/restocking/orders").json()
    assert [o["id"] for o in listed] == [order["id"]]


def test_order_lead_time_is_max_across_items(client):
    items = recs(client, 10_000_000)["items"]
    body = {"items": [{"sku": i["sku"], "quantity": 1} for i in items], "budget": 10_000_000}
    order = client.post("/api/restocking/orders", json=body).json()
    assert order["lead_time_days"] == max(i["lead_time_days"] for i in items)


@pytest.mark.parametrize("body", [
    {"items": [], "budget": 1000},
    {"items": [{"sku": "NOPE-000", "quantity": 1}], "budget": 1000},
    {"items": [{"sku": "WDG-001", "quantity": 0}], "budget": 1000},
    {"items": [{"sku": "WDG-001", "quantity": 100}], "budget": 1},  # over budget
])
def test_invalid_orders_rejected(client, body):
    assert client.post("/api/restocking/orders", json=body).status_code == 400
    assert client.get("/api/restocking/orders").json() == []
