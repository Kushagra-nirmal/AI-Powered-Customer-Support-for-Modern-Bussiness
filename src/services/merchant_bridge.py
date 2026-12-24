"""Production-Grade Multi-Merchant Bridge & Integration Service.

Connects OmniCare to:
- Domino's Pizza / UrbanPiper / Swiggy / ONDC (Food Ordering)
- Amazon SP-API & Flipkart Marketplace (Retail Fulfillment)
- Shiprocket & Delhivery (Carrier Telemetry & GPS)
- Razorpay & Stripe (Payment & Instant Refund Gateways)

The current customer-facing order workflow is demo-only. Provider credentials do not
enable checkout until an approved provider-specific integration is implemented.
"""

import datetime
import os
import random
import re
import urllib.parse
from typing import Any, Dict, Optional, Tuple
from sqlmodel import Session, select

from src.system.logs import logger
from src.data.db_manager import db_manager
from src.data.models.order import OrderRecord
from src.data.models.ticket import Ticket


class MerchantBridge:
    """Provider status and demo order ledger; live merchant adapters are not enabled."""

    def __init__(self):
        # Domino's & Food Services
        self.dominos_api_key = os.getenv("DOMINOS_API_KEY", "")
        self.dominos_store_id = os.getenv("DOMINOS_STORE_ID", "STORE_BLR_042")
        self.urbanpiper_key = os.getenv("URBANPIPER_API_KEY", "")

        # Amazon & Flipkart
        self.amazon_client_id = os.getenv("AMAZON_SP_API_CLIENT_ID", "")
        self.amazon_client_secret = os.getenv("AMAZON_SP_API_SECRET", "")
        self.amazon_refresh_token = os.getenv("AMAZON_REFRESH_TOKEN", "")
        self.flipkart_app_id = os.getenv("FLIPKART_APP_ID", "")

        # Logistics & Telemetry (Shiprocket / Delhivery)
        self.shiprocket_token = os.getenv("SHIPROCKET_API_TOKEN", "")
        self.delhivery_api_key = os.getenv("DELHIVERY_API_KEY", "")

        # Payment & Refund Gateways (Razorpay / Stripe)
        self.razorpay_key_id = os.getenv("RAZORPAY_KEY_ID", "")
        self.razorpay_key_secret = os.getenv("RAZORPAY_KEY_SECRET", "")
        self.stripe_api_key = os.getenv("STRIPE_API_KEY", "")

    def get_bridge_status(self) -> Dict[str, Any]:
        """Report credential configuration without implying that a provider was reached."""
        configs = {
            "amazon": ("Amazon Selling Partner API", bool(self.amazon_client_id and self.amazon_client_secret and self.amazon_refresh_token), "Seller API credentials; not consumer checkout"),
            "dominos": ("Domino's / ordering partner", bool(self.dominos_api_key or self.urbanpiper_key), "Partner credentials required"),
            "swiggy": ("Swiggy partner", bool(os.getenv("SWIGGY_PARTNER_KEY")), "Partner credentials required"),
            "flipkart": ("Flipkart partner", bool(self.flipkart_app_id and os.getenv("FLIPKART_APP_SECRET")), "Partner credentials required"),
            "payments": ("Payment gateway", bool((self.razorpay_key_id and self.razorpay_key_secret) or self.stripe_api_key), "Merchant payment credentials required"),
        }
        return {
            key: {"name": name, "connected": False, "configured": configured,
                  "mode": "CONFIGURED_UNVERIFIED" if configured else "DEMO_ONLY",
                  "latency_ms": None, "protocol": note}
            for key, (name, configured, note) in configs.items()
        }
    async def place_order(
        self,
        platform: str,
        item_name: str,
        quantity: int = 1,
        delivery_address: str = "42 MG Road, Bangalore, Karnataka 560001",
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Create a demo order record; this does not contact a merchant or take payment."""
        qty = max(1, quantity)
        plat_lower = platform.lower()
        now_utc = datetime.datetime.now(datetime.timezone.utc)
        ts_id = int(now_utc.timestamp() * 1000) % 10000000
        rand_id = f"{ts_id:07d}{random.randint(10, 99)}"
        order_id = f"#DEMO-{rand_id}"

        # Orders created by this bridge are demo records; no merchant API is called.
        # Compute estimated demo financials
        subtotal, tax, delivery_fee, total = self._compute_financials(item_name, qty, plat_lower)
        is_food = any(p in plat_lower for p in ["zomato", "swiggy", "domino", "food", "pizza"])

        # All delivery details below are simulation data for the demo UI.
        if is_food:
            carrier_name, vehicle = "Demo courier (simulated)", "Demo vehicle"
            eta_desc = "Demo estimate only: 25–30 minutes"
        else:
            carrier_name, vehicle = "Demo carrier (simulated)", "Demo vehicle"
            eta_desc = "Demo estimate only; no delivery is scheduled"

        txn_id = "DEMO-NO-PAYMENT"
        checkout_url = self._merchant_checkout_url(plat_lower, item_name)

        # Save into PostgreSQL OrderRecord table
        record = {
            "order_id": order_id,
            "user_id": user_id,
            "platform": platform.strip().title(),
            "item_name": item_name.strip(),
            "quantity": qty,
            "delivery_address": delivery_address.strip(),
            "subtotal": f"₹{subtotal:,.2f}",
            "tax": f"₹{tax:,.2f}",
            "delivery_fee": f"₹{delivery_fee:,.2f}",
            "total": f"₹{total:,.2f}",
            "eta_desc": eta_desc,
            "carrier_name": carrier_name,
            "vehicle": vehicle,
            "txn_id": txn_id,
            "is_food": is_food,
            "created_at": now_utc,
            "mode": "DEMO",
            "order_status": "SIMULATED",
            "payment_status": "NOT_PAID",
            "checkout_url": checkout_url,
        }

        self._save_order_record(record)
        return record

    async def track_order(self, order_id: str, user_id: int) -> Dict[str, Any]:
        """Return tracking for a demo order; unknown IDs are never given fabricated tracking."""
        clean_id = order_id.strip()
        if not clean_id.startswith("#"):
            clean_id = f"#{clean_id}"
        clean_id = clean_id.upper()

        # Check PostgreSQL
        record = self._get_order_record(clean_id, user_id)


        if record:
            return {
                "order_id": record.order_id,
                "platform": record.platform,
                "item_name": record.item_name,
                "status": "SIMULATED",
                "eta": record.eta_desc,
                "carrier_name": record.carrier_name,
                "vehicle": record.vehicle,
                "total": record.total,
                "address": record.delivery_address,
                "mode": "DEMO",
                "tracking_source": "SIMULATED",
            }

        return {"order_id": clean_id, "status": "NOT_FOUND", "tracking_source": "NONE"}

    async def process_refund(
        self,
        order_id: str,
        reason: str,
        item_price: float = 458.95,
        user_id: Optional[int] = None,
        customer_email: Optional[str] = "alex.carter@enterprise.com",
    ) -> Dict[str, Any]:
        """Record a refund request for review; this demo does not issue payments or refunds."""
        ticket_id = f"#TICK-{random.randint(1000, 9999)}"
        # A refund requires a verified payment ID and an explicit, provider-backed review.
        # This demo has neither, so it must never issue a payment API request.
        auto_approved = False

        # Save audit record in PostgreSQL
        try:
            with Session(db_manager.engine) as session:
                ticket = Ticket(
                    ticket_id=ticket_id,
                    user_id=user_id,
                    customer_email=customer_email,
                    category="Refund / Return",
                    subject=f"Claim for {order_id}: {reason[:40]}",
                    description=f"Automated policy evaluation for Order {order_id}. Reason: {reason}. Claim amount: ₹{item_price:,.2f}.",
                    status="Pending Review",
                    priority="Medium",
                    assigned_agent="OmniCare Policy Engine",
                    resolution_notes="Demo support request recorded. No refund was requested from a payment provider or issued.",
                )
                session.add(ticket)
                session.commit()
        except Exception as e:
            logger.error("failed_to_save_refund_ticket", error=str(e))

        return {
            "ticket_id": ticket_id,
            "order_id": order_id,
            "auto_approved": auto_approved,
            "amount": item_price,
            "payout_ref": None,
            "mode": "DEMO",
            "message": "Request recorded for review. No refund has been processed.",
        }

    @staticmethod
    def _merchant_checkout_url(platform: str, item_name: str) -> Optional[str]:
        """Return an official site link for human-reviewed checkout."""
        sites = {"amazon": "https://www.amazon.in/s?k=", "flipkart": "https://www.flipkart.com/search?q=", "domino": "https://www.dominos.co.in/", "swiggy": "https://www.swiggy.com/", "zomato": "https://www.zomato.com/"}
        for merchant, url in sites.items():
            if merchant in platform:
                return url + urllib.parse.quote_plus(item_name) if merchant in ("amazon", "flipkart") else url
        return None

    def _compute_financials(self, item_name: str, qty: int, plat_lower: str) -> Tuple[float, float, float, float]:
        """Compute itemized financials (subtotal, tax, delivery fee, total)."""
        is_food = any(p in plat_lower for p in ["zomato", "swiggy", "domino", "food", "pizza"])
        if is_food:
            subtotal = float(399.0 * qty)
            tax = round(subtotal * 0.05, 2)  # 5% GST for food
            delivery_fee = 40.0
        else:
            subtotal = float(24900.0 * qty) if "sony" in item_name.lower() else float(1499.0 * qty)
            tax = round(subtotal * 0.18, 2)  # 18% GST for electronics/retail
            delivery_fee = 0.0 if subtotal > 500 else 50.0

        total = round(subtotal + tax + delivery_fee, 2)
        return subtotal, tax, delivery_fee, total

    def _save_order_record(self, record_dict: Dict[str, Any]) -> None:
        """Persist order record in PostgreSQL."""
        try:
            with Session(db_manager.engine) as session:
                existing = session.get(OrderRecord, record_dict["order_id"])
                if not existing:
                    order_obj = OrderRecord(
                        order_id=record_dict["order_id"],
                        user_id=record_dict.get("user_id"),
                        platform=record_dict["platform"],
                        item_name=record_dict["item_name"],
                        quantity=record_dict["quantity"],
                        delivery_address=record_dict["delivery_address"],
                        subtotal=record_dict["subtotal"],
                        tax=record_dict["tax"],
                        delivery_fee=record_dict["delivery_fee"],
                        total=record_dict["total"],
                        eta_desc=record_dict["eta_desc"],
                        carrier_name=record_dict["carrier_name"],
                        vehicle=record_dict["vehicle"],
                        txn_id=record_dict["txn_id"],
                        is_food=record_dict["is_food"],
                        created_at=record_dict["created_at"],
                    )
                    session.add(order_obj)
                    session.commit()
        except Exception as e:
            logger.error("failed_to_save_order_record_to_db", error=str(e))

    def _get_order_record(self, order_id: str, user_id: int) -> Optional[OrderRecord]:
        """Fetch only an order owned by the authenticated user."""
        try:
            with Session(db_manager.engine) as session:
                stmt = select(OrderRecord).where(
                    OrderRecord.order_id == order_id,
                    OrderRecord.user_id == user_id,
                )
                return session.exec(stmt).first()
        except Exception as e:
            logger.error("failed_to_get_order_record_from_db", error=str(e))
            return None


# Global singleton instance
merchant_bridge = MerchantBridge()
