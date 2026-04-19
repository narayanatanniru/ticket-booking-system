import uuid
from decimal import Decimal
from pydantic import BaseModel


class ProcessPaymentRequest(BaseModel):
    hold_id: uuid.UUID
    user_id: uuid.UUID
    amount: Decimal
    currency: str = "INR"
    payment_method: str
    idempotency_key: str


class PaymentResponse(BaseModel):
    payment_id: uuid.UUID
    external_id: str | None
    hold_id: uuid.UUID
    amount: Decimal
    currency: str
    status: str
    failure_reason: str | None = None

    model_config = {"from_attributes": True}
