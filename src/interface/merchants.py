"""Merchant integration and webhook receiver endpoints."""

from typing import Any, Dict
from fastapi import APIRouter, HTTPException, Request

from src.services.merchant_bridge import merchant_bridge
from src.system.logs import logger

router = APIRouter()


@router.get("/status")
async def get_merchants_status() -> Dict[str, Any]:
    """Report configured credentials; provider reachability is not implied."""
    return merchant_bridge.get_bridge_status()


@router.post("/test-ping/{provider}")
async def test_merchant_ping(provider: str) -> Dict[str, Any]:
    """Test connectivity ping to an external merchant bridge."""
    status = merchant_bridge.get_bridge_status()
    prov_lower = provider.lower()
    if prov_lower not in status:
        raise HTTPException(status_code=404, detail=f"Provider {provider} is not supported")

    info = status[prov_lower]
    return {
        "provider": info["name"],
        "status": "connected" if info["connected"] else "unverified" if info["configured"] else "not_configured",
        "mode": info["mode"],
        "latency_ms": info.get("latency_ms"),
        "message": "No live provider connection is currently verified. " + info["protocol"],
    }


@router.post("/webhooks/{provider}")
async def receive_merchant_webhook(provider: str, request: Request) -> Dict[str, Any]:
    """Acknowledge that provider webhooks are not configured or processed in this demo."""
    try:
        payload = await request.json()
    except Exception:
        payload = {}

    logger.info("merchant_webhook_received", provider=provider, payload_keys=list(payload.keys()))

    return {
        "status": "received",
        "provider": provider,
        "processed": False,
        "message": "No provider signature validation or webhook handler is configured.",
    }
