"""Dynamic MCP Tool Registry and Schema Discovery.

Indexes tools across the three-level hierarchy:
- Level 1: Atomic (direct DB/API/GPS calculations)
- Level 2: Composed (multi-system chains e.g. order placement + billing)
- Level 3: Workflow (human-gated approvals, refund thresholds, escalation protocols)
"""

from typing import Any, Callable, Dict, List, Optional
from src.agent.tools.jarvis_tools import (
    place_order,
    track_order,
    get_live_courier_gps,
    update_delivery_instructions,
    cancel_or_refund_order,
    generate_ai_image,
    generate_ai_video,
)
from src.agent.tools.specialist_tools import (
    search_knowledge_base,
    create_support_ticket,
    get_ticket_status,
    request_refund_or_replacement,
    escalate_to_human_agent,
)
from src.mcp_server.protocol import MCPToolDefinition


class ToolRegistry:
    """Enterprise MCP Tool Registry with automatic JSON-schema extraction."""

    def __init__(self):
        self._tools: Dict[str, Any] = {}
        self._metadata: Dict[str, MCPToolDefinition] = {}
        self._register_default_tools()

    def _register_default_tools(self):
        # Level 1: Atomic Tools
        self.register_tool(
            name="get_live_courier_gps",
            fn=get_live_courier_gps,
            description="Retrieve high-precision real-time GPS coordinates, vehicle speed, and distance remaining in meters.",
            category="atomic",
            parameters={
                "type": "object",
                "properties": {"order_id": {"type": "string", "description": "Order identifier e.g. #ORD-12345"}},
                "required": ["order_id"],
            },
        )
        self.register_tool(
            name="search_knowledge_base",
            fn=search_knowledge_base,
            description="Search grounded enterprise knowledge base for official policies, return rules, and technical SOPs.",
            category="atomic",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query keywords or questions"},
                    "category": {"type": "string", "description": "Optional category filter ('Policy', 'Technical Support')"},
                },
                "required": ["query"],
            },
        )
        self.register_tool(
            name="get_ticket_status",
            fn=get_ticket_status,
            description="Lookup the live status, resolution notes, and SLA timeline of an existing support ticket.",
            category="atomic",
            parameters={
                "type": "object",
                "properties": {"ticket_id": {"type": "string", "description": "Ticket identifier e.g. #TICK-1234"}},
                "required": ["ticket_id"],
            },
        )

        # Level 2: Composed Tools
        self.register_tool(
            name="place_order",
            fn=place_order,
            description="Autonomous multi-platform food & retail order placement with itemized billing, taxes, and persistent ledger.",
            category="composed",
            parameters={
                "type": "object",
                "properties": {
                    "platform": {"type": "string", "description": "Merchant name e.g. Domino's, Swiggy, Amazon, Flipkart"},
                    "item_name": {"type": "string", "description": "Item description or food title"},
                    "quantity": {"type": "integer", "description": "Quantity to order", "default": 1},
                    "delivery_address": {"type": "string", "description": "Shipping or drop-off address"},
                },
                "required": ["platform", "item_name"],
            },
        )
        self.register_tool(
            name="track_order",
            fn=track_order,
            description="Track real-time delivery milestones, assigned courier, GPS location, and dynamic ETA.",
            category="composed",
            parameters={
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Order identifier e.g. #ORD-12345"},
                    "platform": {"type": "string", "description": "Platform or website name", "default": "Amazon"},
                },
                "required": ["order_id"],
            },
        )
        self.register_tool(
            name="update_delivery_instructions",
            fn=update_delivery_instructions,
            description="Transmit live delivery notes, gate codes, or drop-off instructions directly to the courier.",
            category="composed",
            parameters={
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Order identifier e.g. #ORD-12345"},
                    "instructions": {"type": "string", "description": "Instructions for driver"},
                },
                "required": ["order_id", "instructions"],
            },
        )

        # Level 3: Workflow Tools (Governance & Human Approval Gates)
        self.register_tool(
            name="cancel_or_refund_order",
            fn=cancel_or_refund_order,
            description="Autonomous order cancellation and refund execution with in-transit safety checks.",
            category="workflow",
            parameters={
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Order identifier e.g. #ORD-12345"},
                    "reason": {"type": "string", "description": "Reason for cancellation", "default": "Customer request"},
                },
                "required": ["order_id"],
            },
        )
        self.register_tool(
            name="request_refund_or_replacement",
            fn=request_refund_or_replacement,
            description="Deterministic refund decision engine with automatic approval under threshold or human manager gate.",
            category="workflow",
            parameters={
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Order identifier"},
                    "action_type": {"type": "string", "description": "'refund' or 'replacement'"},
                    "amount": {"type": "number", "description": "Refund amount"},
                    "reason": {"type": "string", "description": "Customer complaint reason"},
                    "currency": {"type": "string", "description": "Currency code", "default": "INR"},
                },
                "required": ["order_id", "action_type", "amount", "reason"],
            },
        )
        self.register_tool(
            name="create_support_ticket",
            fn=create_support_ticket,
            description="Create persistent enterprise support ticket with SLA priority rating in PostgreSQL.",
            category="workflow",
            parameters={
                "type": "object",
                "properties": {
                    "subject": {"type": "string", "description": "Ticket subject line"},
                    "description": {"type": "string", "description": "Detailed explanation of customer issue"},
                    "category": {"type": "string", "description": "Support category e.g. 'Order & Delivery'"},
                    "priority": {"type": "string", "description": "'Low', 'Medium', 'High', 'Critical'"},
                    "customer_email": {"type": "string", "description": "Customer contact email"},
                },
                "required": ["subject", "description"],
            },
        )
        self.register_tool(
            name="escalate_to_human_agent",
            fn=escalate_to_human_agent,
            description="Route high-severity or frustrated customer incidents to Senior Human Support Specialist with context preservation.",
            category="workflow",
            parameters={
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Reason for human specialist escalation"},
                    "priority": {"type": "string", "description": "'High' or 'Critical'"},
                    "customer_sentiment": {"type": "string", "description": "Customer emotional tone"},
                    "context_summary": {"type": "string", "description": "Brief summary of conversation context"},
                },
                "required": ["reason"],
            },
        )

    def register_tool(
        self,
        name: str,
        fn: Any,
        description: str,
        category: str = "atomic",
        parameters: Optional[Dict[str, Any]] = None,
    ):
        self._tools[name] = fn
        self._metadata[name] = MCPToolDefinition(
            name=name,
            description=description,
            inputSchema=parameters or {"type": "object", "properties": {}},
            category=category,
        )

    def get_tool(self, name: str) -> Optional[Any]:
        return self._tools.get(name)

    def list_tools(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": meta.name,
                "description": meta.description,
                "inputSchema": meta.inputSchema,
                "category": meta.category,
            }
            for meta in self._metadata.values()
        ]


tool_registry = ToolRegistry()
