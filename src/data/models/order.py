"""Order record model for persistent storage of customer orders."""

from datetime import datetime, timezone
from typing import Optional
from sqlmodel import Field, SQLModel


def _get_utc_now() -> datetime:
    return datetime.now(timezone.utc)


class OrderRecord(SQLModel, table=True):
    """Order record model stored in PostgreSQL for persistent order tracking and ledger."""

    __tablename__ = "order_records"

    order_id: str = Field(primary_key=True, index=True)
    user_id: Optional[int] = Field(default=None, index=True)
    platform: str = Field(index=True)
    item_name: str
    quantity: int = Field(default=1)
    delivery_address: str
    subtotal: str
    tax: str
    delivery_fee: str
    total: str
    eta_desc: str
    carrier_name: str
    vehicle: str
    txn_id: str
    is_food: bool = Field(default=False)
    created_at: datetime = Field(default_factory=_get_utc_now)
