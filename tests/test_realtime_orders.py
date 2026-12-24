"""Integration tests for real-time ordering and live GPS tracking telemetry."""

import urllib.parse
import uuid
import pytest
from httpx import AsyncClient, ASGITransport
from src.main import app
from src.agent.tools.jarvis_tools import (
    place_order,
    track_order,
    get_live_courier_gps,
    update_delivery_instructions,
    cancel_or_refund_order,
)


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def _get_auth_headers(ac: AsyncClient) -> dict:
    email = f"order_test_{uuid.uuid4().hex[:8]}@example.com"
    reg = await ac.post("/api/v1/auth/register", json={"email": email, "password": "SecurePassword123!"})
    token = reg.json()["token"]["access_token"]
    sess = await ac.post("/api/v1/auth/session", headers={"Authorization": f"Bearer {token}"})
    sess_token = sess.json()["token"]["access_token"]
    return {"Authorization": f"Bearer {sess_token}"}


@pytest.mark.anyio
async def test_order_creation_and_telemetry_flow():
    """Test creating an order via REST API, retrieving telemetry, updating instructions, and advancing stage."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        headers = await _get_auth_headers(ac)

        # 1. Create Order
        res = await ac.post(
            "/api/v1/orders",
            headers=headers,
            json={
                "platform": "Domino's",
                "item_name": "Paneer Makhani Gourmet Pizza",
                "quantity": 2,
                "delivery_address": "Flat 304, Palm Grove Heights, Indiranagar, Bangalore",
                "special_instructions": "Gate code is #9921. Please do not ring bell.",
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        order = data["order"]
        order_id = order["order_id"]
        assert order_id.startswith("#")
        assert "Paneer Makhani" in order["item_name"]
        assert order["carrier_name"]

        slug = urllib.parse.quote(order_id)

        # 2. Get Order Details
        get_res = await ac.get(f"/api/v1/orders/{slug}", headers=headers)
        assert get_res.status_code == 200
        assert get_res.json()["order_id"] == order_id

        # 3. List Orders
        list_res = await ac.get("/api/v1/orders?limit=10", headers=headers)
        assert list_res.status_code == 200
        assert any(o["order_id"] == order_id for o in list_res.json())

        # 4. Get Live Telemetry Snapshot
        tel_res = await ac.get(f"/api/v1/orders/{slug}/telemetry", headers=headers)
        assert tel_res.status_code == 200
        t_data = tel_res.json()
        assert t_data["order_id"] == order_id
        assert "current_coordinates" in t_data
        assert "latitude" in t_data["current_coordinates"]
        assert "longitude" in t_data["current_coordinates"]
        assert "speed_kmh" in t_data
        assert "assigned_driver" in t_data
        assert t_data["assigned_driver"]["phone"]
        assert "Gate code is #9921" in t_data["special_instructions"]

        # 5. Update Delivery Instructions
        inst_res = await ac.post(
            f"/api/v1/orders/{slug}/instructions",
            headers=headers,
            json={"instructions": "Leave with security guard if not answering phone."},
        )
        assert inst_res.status_code == 200
        assert "instructions" in inst_res.json()

        # 6. Simulate Advancing Stage
        adv_res = await ac.post(f"/api/v1/orders/{slug}/simulate-advance?stage=OUT_FOR_DELIVERY", headers=headers)
        assert adv_res.status_code == 200
        assert adv_res.json()["new_stage"] == "OUT_FOR_DELIVERY"


@pytest.mark.anyio
async def test_order_early_cancellation_and_refund():
    """Test creating an order in early CONFIRMED stage and verifying cancellation."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        headers = await _get_auth_headers(ac)
        res = await ac.post(
            "/api/v1/orders",
            headers=headers,
            json={
                "platform": "Swiggy",
                "item_name": "Cold Pressed Orange Juice",
                "quantity": 1,
            },
        )
        assert res.status_code == 200
        order_id = res.json()["order"]["order_id"]
        slug = urllib.parse.quote(order_id)

        # Cancel order
        cancel_res = await ac.post(
            f"/api/v1/orders/{slug}/cancel",
            headers=headers,
            json={"reason": "Placed by accident."},
        )
        assert cancel_res.status_code == 200
        c_data = cancel_res.json()
        assert c_data["order_id"] == order_id
        assert c_data["status"] == "cancelled"


def test_agent_realtime_ordering_and_telemetry_tools():
    """Test LangGraph agent tools: place_order, track_order, get_live_courier_gps, instructions."""
    # 1. Place order preview
    place_out = place_order.invoke({
        "platform": "Domino's",
        "item_name": "Spicy Peppy Paneer Pizza",
        "quantity": 1,
        "delivery_address": "77 Residency Road, Bangalore",
    })
    assert "Demo order preview" in place_out or "Domino" in place_out

    # 2. Track order
    track_out = track_order.invoke({"order_id": "#ORD-12345", "platform": "Domino's"})
    assert "orders" in track_out.lower() or "app" in track_out.lower()

    # 3. Get live GPS telemetry tool
    gps_out = get_live_courier_gps.invoke({"order_id": "#ORD-12345"})
    assert "gps" in gps_out.lower() or "courier" in gps_out.lower()

    # 4. Update instructions tool
    note_out = update_delivery_instructions.invoke({
        "order_id": "#ORD-12345",
        "instructions": "Call when entering gate.",
    })
    assert "instructions" in note_out.lower() or "provider" in note_out.lower()
