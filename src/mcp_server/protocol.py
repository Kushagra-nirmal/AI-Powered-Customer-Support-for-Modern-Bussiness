"""Model Context Protocol (MCP) 2026 Specification & JSON-RPC 2.0 Schemas."""

from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class MCPJsonRpcRequest(BaseModel):
    """JSON-RPC 2.0 Request for MCP Server protocol."""
    jsonrpc: str = Field(default="2.0", description="Must be exactly 2.0")
    id: Optional[Union[str, int]] = Field(default=None, description="Request identifier")
    method: str = Field(..., description="MCP method (e.g., initialize, tools/list, tools/call)")
    params: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Method parameters")


class MCPError(BaseModel):
    """Structured Error Recovery Framework (SERF) error envelope."""
    code: int
    message: str
    data: Optional[Dict[str, Any]] = None


class MCPJsonRpcResponse(BaseModel):
    """JSON-RPC 2.0 Response for MCP Server protocol."""
    jsonrpc: str = "2.0"
    id: Optional[Union[str, int]] = None
    result: Optional[Any] = None
    error: Optional[MCPError] = None


class MCPToolParameterSchema(BaseModel):
    type: str = "object"
    properties: Dict[str, Any] = Field(default_factory=dict)
    required: List[str] = Field(default_factory=list)


class MCPToolDefinition(BaseModel):
    name: str
    description: str
    inputSchema: Dict[str, Any]
    category: Optional[str] = "atomic"  # atomic, composed, workflow
