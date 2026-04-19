import uuid
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel


class HoldRequest(BaseModel):
    event_id: uuid.UUID
    seat_ids: list[uuid.UUID]


class HoldResponse(BaseModel):
    hold_id: uuid.UUID
    event_id: uuid.UUID
    seat_ids: list[uuid.UUID]
    expires_at: datetime
    status: str

    model_config = {"from_attributes": True}


class ConfirmRequest(BaseModel):
    hold_id: uuid.UUID
    payment_method: str
    idempotency_key: str


class BookingResponse(BaseModel):
    booking_id: uuid.UUID
    event_id: uuid.UUID
    hold_id: uuid.UUID
    payment_id: str
    amount: Decimal
    currency: str
    status: str
    confirmation_no: str
    created_at: datetime

    model_config = {"from_attributes": True}
