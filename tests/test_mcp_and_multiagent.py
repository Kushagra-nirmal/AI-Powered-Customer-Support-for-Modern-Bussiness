"""Integration tests for MCP 2026 server and 4-Agent Copilot orchestration."""

import pytest
from httpx import AsyncClient, ASGITransport
from src.main import app
from src.mcp_server.breaker import CircuitBreaker, BreakerState


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_mcp_well_known_discovery():
    """Test standard /.well-known/mcp-server capability discovery metadata."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.get("/.well-known/mcp-server")
        assert res.status_code == 200
        data = res.json()
        assert data["mcp_version"] == "2026-01-20"
        assert "server_info" in data
        assert "capabilities" in data
        assert data["capabilities"]["tools"]["count"] >= 8
        assert data["endpoints"]["rpc"] == "/mcp"


@pytest.mark.anyio
async def test_mcp_rpc_handshake_and_tool_listing():
    """Test JSON-RPC 2.0 initialize and tools/list protocol methods."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # 1. Initialize
        init_res = await ac.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": "1", "method": "initialize", "params": {}},
            headers={"X-Tenant-Id": "acme-corp"},
        )
        assert init_res.status_code == 200
        init_data = init_res.json()
        assert init_data["result"]["protocolVersion"] == "2026-01-20"
        assert "tools" in init_data["result"]["capabilities"]

        # 2. tools/list
        list_res = await ac.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": "2", "method": "tools/list", "params": {}},
        )
        assert list_res.status_code == 200
        tools = list_res.json()["result"]["tools"]
        tool_names = [t["name"] for t in tools]
        assert "place_order" in tool_names
        assert "track_order" in tool_names
        assert "get_live_courier_gps" in tool_names
        assert "search_knowledge_base" in tool_names
        assert "cancel_or_refund_order" in tool_names


@pytest.mark.anyio
async def test_mcp_tool_execution_and_circuit_breaker():
    """Test remote tool execution via JSON-RPC 2.0 tools/call and circuit breaker protection."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # 1. Call place_order via MCP
        call_res = await ac.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": "call-1",
                "method": "tools/call",
                "params": {
                    "name": "place_order",
                    "arguments": {
                        "platform": "Domino's",
                        "item_name": "Garlic Breadsticks & Coke",
                        "quantity": 1,
                    },
                },
            },
            headers={"X-Tenant-Id": "acme-corp"},
        )
        assert call_res.status_code == 200
        data = call_res.json()
        assert data["result"]["isError"] is False
        content_text = data["result"]["content"][0]["text"]
        assert "Demo order preview" in content_text or "Domino" in content_text

        # 2. Call get_live_courier_gps via MCP
        gps_res = await ac.post(
            "/mcp",
            json={
                "jsonrpc": "2.0",
                "id": "call-2",
                "method": "tools/call",
                "params": {
                    "name": "get_live_courier_gps",
                    "arguments": {"order_id": "#ORD-12345"},
                },
            },
        )
        assert gps_res.status_code == 200
        gps_data = gps_res.json()
        assert gps_data["result"]["isError"] is False
        assert "courier" in gps_data["result"]["content"][0]["text"].lower()


def test_circuit_breaker_state_transitions():
    """Test circuit breaker 3-state transitions (Closed -> Open -> Half-Open -> Closed)."""
    cb = CircuitBreaker("test_breaker", failure_threshold=2, recovery_timeout_seconds=0.1)
    assert cb.state == BreakerState.CLOSED
    assert cb.can_execute() is True

    # 1 failure
    cb.record_failure(Exception("Transient failure 1"))
    assert cb.state == BreakerState.CLOSED

    # 2 failures -> trip to OPEN
    cb.record_failure(Exception("Transient failure 2"))
    assert cb.state == BreakerState.OPEN
    assert cb.can_execute() is False

    # Wait for recovery timeout
    import time
    time.sleep(0.15)
    # Probing -> HALF_OPEN
    assert cb.can_execute() is True
    assert cb.state == BreakerState.HALF_OPEN

    # Success -> CLOSED
    cb.record_success()
    assert cb.state == BreakerState.CLOSED
    assert cb.failure_count == 0


@pytest.mark.anyio
async def test_four_agent_copilot_orchestration():
    """Test 4-Agent Copilot pipeline (Planner -> Retriever -> Synthesizer -> Critic)."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        res = await ac.post(
            "/api/v1/copilot/run",
            json={"query": "Can I return electronic items within 30 days and what is the policy?"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "completed"
        assert data["run_id"].startswith("run_")
        assert len(data["citations"]) >= 1
        assert "[S1]" in data["response"]
        assert data["critic"]["approved"] is True
        assert data["execution_time_ms"] > 0
