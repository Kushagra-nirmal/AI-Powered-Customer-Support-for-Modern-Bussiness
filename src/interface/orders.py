"""Real-Time Orders and Live Telemetry Endpoints for OmniCare & JARVIS."""

import datetime
import random
import urllib.parse
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from src.data.db_manager import db_manager
from src.data.models.order import OrderRecord
from src.data.models.session import Session as UserSession
from src.interface.auth import get_current_session
from src.services.merchant_bridge import merchant_bridge
from src.services.telemetry_engine import telemetry_engine
from src.system.logs import logger

router = APIRouter()


def _get_owned_order(order_id: str, user_id: int) -> Optional[OrderRecord]:
    """Return an order only to the authenticated user who created it."""
    order = telemetry_engine.get_order_from_db(order_id)
    if order is None or order.user_id != user_id:
        return None
    return order


class OrderCreateRequest(BaseModel):
    platform: Optional[str] = Field(default=None, description="Merchant platform (Domino's, Swiggy, Amazon, Flipkart, etc.)")
    merchant: Optional[str] = Field(default=None, description="Alternative alias for platform")
    item_name: Optional[str] = Field(default=None, description="Item or food ordered")
    items: Optional[Any] = Field(default=None, description="List or object of items")
    quantity: int = Field(default=1, ge=1, le=100)
    delivery_address: Optional[str] = Field(default="42 MG Road, Bengaluru, Karnataka 560001")
    customer_name: Optional[str] = Field(default=None)
    special_instructions: Optional[str] = Field(default=None)


class DeliveryInstructionsRequest(BaseModel):
    instructions: str = Field(..., description="Special instructions for rider (e.g., Gate code, Call on arrival)")


class OrderCancelRequest(BaseModel):
    reason: Optional[str] = Field(default="Customer requested cancellation")


@router.post("", response_model=Dict[str, Any])
async def create_order(
    req: OrderCreateRequest,
    current_session: UserSession = Depends(get_current_session),
) -> Dict[str, Any]:
    """Create a clearly labeled demo order preview; no merchant checkout occurs."""
    try:
        target_platform = req.platform or req.merchant or "Domino's"
        if req.item_name:
            target_item = req.item_name
        elif isinstance(req.items, list) and req.items:
            first_item = req.items[0]
            target_item = first_item.get("name", "Gourmet Order Item") if isinstance(first_item, dict) else str(first_item)
        elif req.items:
            target_item = str(req.items)
        else:
            target_item = "Gourmet Pizza & Sides"

        record = await merchant_bridge.place_order(
            platform=target_platform,
            item_name=target_item,
            quantity=req.quantity,
            delivery_address="Not collected (demo preview)",
            user_id=current_session.user_id,
        )
        if req.special_instructions:
            telemetry_engine.set_delivery_instructions(record["order_id"], req.special_instructions)

        logger.info("order_created_successfully", order_id=record["order_id"], platform=target_platform)
        return {
            "success": True,
            "mode": "DEMO",
            "order_status": "SIMULATED",
            "payment_status": "NOT_PAID",
            "pricing_status": "ESTIMATE_ONLY",
            "checkout_url": record.get("checkout_url"),
            "order": record,
            "order_id": record["order_id"],
            "platform": record.get("platform", target_platform),
            "merchant": record.get("platform", target_platform),
            "courier_name": record.get("carrier_name", "Not assigned"),
            "courier_vehicle": record.get("vehicle", "Not assigned"),
            "delivery_address": record.get("delivery_address"),
            "estimated_delivery_minutes": None,
            "telemetry_stream_url": f"/api/v1/orders/{urllib.parse.quote(record['order_id'])}/stream",
            "telemetry_snapshot_url": f"/api/v1/orders/{urllib.parse.quote(record['order_id'])}/telemetry",
        }
    except Exception as e:
        logger.error("order_creation_failed", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to place order: {str(e)}")


@router.get("", response_model=List[Dict[str, Any]])
async def list_orders(
    platform: Optional[str] = Query(None, description="Filter by platform (e.g. Domino's, Amazon, Swiggy)"),
    limit: int = Query(25, ge=1, le=100),
    current_session: UserSession = Depends(get_current_session),
) -> List[Dict[str, Any]]:
    """List recent customer orders from PostgreSQL."""
    try:
        with Session(db_manager.engine) as session:
            stmt = select(OrderRecord).where(OrderRecord.user_id == current_session.user_id).order_by(OrderRecord.created_at.desc()).limit(limit)
            if platform:
                stmt = stmt.where(OrderRecord.platform.ilike(f"%{platform}%"))
            orders = session.exec(stmt).all()
            return [
                {
                    "order_id": o.order_id,
                    "platform": o.platform,
                    "item_name": o.item_name,
                    "quantity": o.quantity,
                    "delivery_address": o.delivery_address,
                    "subtotal": o.subtotal,
                    "tax": o.tax,
                    "delivery_fee": o.delivery_fee,
                    "total": o.total,
                    "eta_desc": o.eta_desc,
                    "carrier_name": o.carrier_name,
                    "vehicle": o.vehicle,
                    "txn_id": o.txn_id,
                    "is_food": o.is_food,
                    "mode": "DEMO",
                    "payment_status": "NOT_PAID",
                    "created_at": o.created_at.isoformat() if hasattr(o.created_at, "isoformat") else str(o.created_at),
                }
                for o in orders
            ]
    except Exception as e:
        logger.error("list_orders_failed", error=str(e), exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to retrieve orders: {str(e)}")


@router.get("/{order_id}", response_model=Dict[str, Any])
async def get_order_details(order_id: str, current_session: UserSession = Depends(get_current_session)) -> Dict[str, Any]:
    """Get full details of a specific order."""
    clean_id = urllib.parse.unquote(order_id).strip()
    order = _get_owned_order(clean_id, current_session.user_id)
    if not order:
        raise HTTPException(status_code=404, detail=f"Order {clean_id} not found")

    return {
        "order_id": order.order_id,
        "platform": order.platform,
        "item_name": order.item_name,
        "quantity": order.quantity,
        "delivery_address": order.delivery_address,
        "subtotal": order.subtotal,
        "tax": order.tax,
        "delivery_fee": order.delivery_fee,
        "total": order.total,
        "eta_desc": order.eta_desc,
        "carrier_name": order.carrier_name,
        "vehicle": order.vehicle,
        "txn_id": order.txn_id,
        "is_food": order.is_food,
        "mode": "DEMO",
        "payment_status": "NOT_PAID",
        "created_at": order.created_at.isoformat() if hasattr(order.created_at, "isoformat") else str(order.created_at),
    }


@router.get("/{order_id}/telemetry", response_model=Dict[str, Any])
async def get_order_telemetry(order_id: str, current_session: UserSession = Depends(get_current_session)) -> Dict[str, Any]:
    """Get simulated GPS preview for a demo order in the local ledger."""
    clean_id = urllib.parse.unquote(order_id).strip()
    if not _get_owned_order(clean_id, current_session.user_id):
        raise HTTPException(status_code=404, detail="Order not found in this app")
    telemetry = telemetry_engine.compute_telemetry(clean_id)
    telemetry["mode"] = "DEMO"
    telemetry["tracking_source"] = "SIMULATED"
    return telemetry


@router.get("/{order_id}/stream")
async def stream_order_telemetry(order_id: str, current_session: UserSession = Depends(get_current_session)):
    """Stream simulated demo telemetry; this is not a merchant courier feed."""
    clean_id = urllib.parse.unquote(order_id).strip()
    if not _get_owned_order(clean_id, current_session.user_id):
        raise HTTPException(status_code=404, detail="Order not found in this app")
    return StreamingResponse(
        telemetry_engine.stream_telemetry_events(clean_id, poll_interval=2.0),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/{order_id}/instructions", response_model=Dict[str, Any])
async def add_delivery_instructions(
    order_id: str,
    req: DeliveryInstructionsRequest,
    current_session: UserSession = Depends(get_current_session),
) -> Dict[str, Any]:
    """Save delivery instructions on a demo order; do not claim a courier was notified."""
    clean_id = urllib.parse.unquote(order_id).strip()
    if not _get_owned_order(clean_id, current_session.user_id):
        raise HTTPException(status_code=404, detail="Order not found in this app")
    telemetry_engine.set_delivery_instructions(clean_id, req.instructions)
    logger.info("delivery_instructions_updated", order_id=clean_id, instructions=req.instructions)
    return {
        "status": "success",
        "order_id": clean_id,
        "instructions": req.instructions,
        "mode": "DEMO",
        "message": "Instructions saved to this demo order. No courier was contacted.",
    }


@router.post("/{order_id}/cancel", response_model=Dict[str, Any])
async def cancel_order(
    order_id: str,
    req: OrderCancelRequest,
    current_session: UserSession = Depends(get_current_session),
) -> Dict[str, Any]:
    """Mark a demo order cancelled; no merchant cancellation or refund is sent."""
    clean_id = urllib.parse.unquote(order_id).strip()
    if not _get_owned_order(clean_id, current_session.user_id):
        raise HTTPException(status_code=404, detail="Order not found in this app")
    current_telemetry = telemetry_engine.compute_telemetry(clean_id)
    stage = current_telemetry["stage"]

    # If already out for delivery or delivered, cancellation requires human intervention
    if stage in ("OUT_FOR_DELIVERY", "APPROACHING", "DELIVERED"):
        raise HTTPException(
            status_code=400,
            detail=f"Order is already {stage.replace('_', ' ').title()}. Cannot cancel automatically. Please submit a support ticket.",
        )

    # Update stage to CANCELLED in override
    telemetry_engine.set_override_stage(clean_id, "CANCELLED")
    logger.info("order_cancelled", order_id=clean_id, reason=req.reason)

    return {
        "status": "cancelled",
        "order_id": clean_id,
        "reason": req.reason,
        "mode": "DEMO",
        "refund_initiated": False,
        "refund_amount": None,
        "message": "Demo order marked cancelled. No merchant cancellation or refund was sent.",
    }


@router.post("/{order_id}/simulate-advance", response_model=Dict[str, Any])
async def simulate_advance_stage(
    order_id: str,
    stage: str = Query(..., description="Target stage: CONFIRMED, PREPARING, PICKED_UP, OUT_FOR_DELIVERY, APPROACHING, DELIVERED"),
    current_session: UserSession = Depends(get_current_session),
) -> Dict[str, Any]:
    """Manually advance or override the milestone stage of an order for live demonstrations and testing."""
    clean_id = urllib.parse.unquote(order_id).strip()
    if not _get_owned_order(clean_id, current_session.user_id):
        raise HTTPException(status_code=404, detail="Order not found in this app")
    valid_stages = ["CONFIRMED", "PREPARING", "PICKED_UP", "OUT_FOR_DELIVERY", "APPROACHING", "DELIVERED", "CANCELLED"]
    stage_upper = stage.upper()
    if stage_upper not in valid_stages:
        raise HTTPException(status_code=400, detail=f"Invalid stage. Must be one of: {valid_stages}")

    telemetry_engine.set_override_stage(clean_id, stage_upper)
    new_telemetry = telemetry_engine.compute_telemetry(clean_id)
    return {
        "status": "stage_advanced",
        "order_id": clean_id,
        "new_stage": stage_upper,
        "telemetry": new_telemetry,
    }
