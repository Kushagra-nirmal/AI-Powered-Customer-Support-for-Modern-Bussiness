"""Production-Grade Model Context Protocol (MCP) Server Router.

Implements Component 1, 4, 5, 6, 7, 10 & 12 from the Production-Grade MCP specification:
- Streamable JSON-RPC 2.0 dispatch pipeline (`POST /mcp`)
- Capability Discovery (`GET /.well-known/mcp-server`)
- Circuit-broken execution with Structured Error Recovery (SERF)
"""

import time
import uuid
from typing import Any, Dict
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import JSONResponse

from src.mcp_server.breaker import BreakerState, get_circuit_breaker
from src.mcp_server.protocol import (
    MCPError,
    MCPJsonRpcRequest,
    MCPJsonRpcResponse,
)
from src.mcp_server.registry import tool_registry
from src.system.logs import logger

router = APIRouter()


@router.get("/.well-known/mcp-server", tags=["mcp"])
async def mcp_capability_discovery():
    """Unauthenticated capability metadata describing MCP Server capabilities."""
    return {
        "mcp_version": "2026-01-20",
        "server_info": {
            "name": "OmniCare-Atlas-MCP",
            "version": "1.0.0",
            "description": "Production-Grade MCP Server for Real-Time Ordering, Telemetry, and Customer Support",
        },
        "capabilities": {
            "tools": {
                "list_changed": False,
                "count": len(tool_registry.list_tools()),
            },
            "prompts": {
                "list_changed": False,
            },
            "resources": {
                "subscribe": True,
                "list_changed": False,
            },
            "logging": {},
        },
        "endpoints": {
            "rpc": "/mcp",
            "health": "/mcp/healthz",
            "well_known": "/.well-known/mcp-server",
        },
        "governance": {
            "tenant_enforced": True,
            "circuit_breakers_active": True,
            "structured_errors": "SERF-v1",
        },
    }


@router.get("/mcp/healthz", tags=["mcp"])
async def mcp_health():
    """Liveness probe for MCP server."""
    return {
        "status": "healthy",
        "service": "mcp-server",
        "timestamp": time.time(),
        "registered_tools": len(tool_registry.list_tools()),
    }


@router.post("/mcp", response_model=MCPJsonRpcResponse, tags=["mcp"])
async def mcp_rpc_dispatch(
    req: MCPJsonRpcRequest,
    x_tenant_id: str = Header(default="default-tenant", alias="X-Tenant-Id"),
):
    """Main Streamable JSON-RPC 2.0 dispatch pipeline for MCP host clients (Claude Desktop, Cursor, Atlas Copilot)."""
    method = req.method
    req_id = req.id or str(uuid.uuid4())
    params = req.params or {}

    logger.info("mcp_request_received", method=method, req_id=req_id, tenant=x_tenant_id)

    # 1. Method: initialize
    if method == "initialize":
        return MCPJsonRpcResponse(
            jsonrpc="2.0",
            id=req_id,
            result={
                "protocolVersion": "2026-01-20",
                "capabilities": {
                    "tools": {"listChanged": False},
                    "logging": {},
                },
                "serverInfo": {
                    "name": "OmniCare-Atlas-MCP",
                    "version": "1.0.0",
                },
            },
        )

    # 2. Method: tools/list
    elif method == "tools/list":
        return MCPJsonRpcResponse(
            jsonrpc="2.0",
            id=req_id,
            result={"tools": tool_registry.list_tools()},
        )

    # 3. Method: tools/call
    elif method == "tools/call":
        tool_name = params.get("name")
        tool_args = params.get("arguments", {})

        if not tool_name:
            return MCPJsonRpcResponse(
                jsonrpc="2.0",
                id=req_id,
                error=MCPError(
                    code=-32602,
                    message="Missing 'name' in tools/call parameters",
                    data={"retryable": False, "hint": "Provide a valid tool name"},
                ),
            )

        tool_fn = tool_registry.get_tool(tool_name)
        if not tool_fn:
            return MCPJsonRpcResponse(
                jsonrpc="2.0",
                id=req_id,
                error=MCPError(
                    code=-32601,
                    message=f"Tool '{tool_name}' not found",
                    data={"retryable": False, "hint": "Query tools/list to see available tools"},
                ),
            )

        # Circuit Breaker Check
        breaker = get_circuit_breaker(tool_name)
        if not breaker.can_execute():
            logger.warning("mcp_circuit_breaker_rejected", tool=tool_name, tenant=x_tenant_id)
            return MCPJsonRpcResponse(
                jsonrpc="2.0",
                id=req_id,
                error=MCPError(
                    code=-32000,
                    message=f"Circuit breaker for tool '{tool_name}' is currently OPEN (Protection Mode)",
                    data={
                        "retryable": True,
                        "retry_after_seconds": breaker.recovery_timeout_seconds,
                        "hint": "Downstream service experiencing high failure rate. Retry after cooling down.",
                    },
                ),
            )

        # Execute Tool
        t0 = time.perf_counter()
        try:
            # Check if function is a LangChain tool or regular callable
            if hasattr(tool_fn, "invoke"):
                output = tool_fn.invoke(tool_args)
            elif hasattr(tool_fn, "ainvoke"):
                output = await tool_fn.ainvoke(tool_args)
            elif callable(tool_fn):
                output = tool_fn(**tool_args)
            else:
                output = str(tool_fn)

            duration_ms = round((time.perf_counter() - t0) * 1000, 2)
            breaker.record_success()

            logger.info("mcp_tool_executed_successfully", tool=tool_name, duration_ms=duration_ms)
            return MCPJsonRpcResponse(
                jsonrpc="2.0",
                id=req_id,
                result={
                    "content": [{"type": "text", "text": str(output)}],
                    "isError": False,
                    "metadata": {
                        "execution_time_ms": duration_ms,
                        "tenant": x_tenant_id,
                    },
                },
            )
        except Exception as e:
            breaker.record_failure(e)
            logger.error("mcp_tool_execution_failed", tool=tool_name, error=str(e), exc_info=True)
            return MCPJsonRpcResponse(
                jsonrpc="2.0",
                id=req_id,
                result={
                    "content": [{"type": "text", "text": f"Error executing tool {tool_name}: {str(e)}"}],
                    "isError": True,
                },
                error=MCPError(
                    code=-32603,
                    message=f"Tool execution failed: {str(e)}",
                    data={"retryable": True, "hint": "Check argument format and underlying resources."},
                ),
            )

    # 4. Unknown Method
    else:
        return MCPJsonRpcResponse(
            jsonrpc="2.0",
            id=req_id,
            error=MCPError(
                code=-32601,
                message=f"Method '{method}' not implemented",
                data={"retryable": False, "hint": "Supported methods: initialize, tools/list, tools/call"},
            ),
        )
