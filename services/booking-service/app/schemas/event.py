import uuid
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel


class SeatResponse(BaseModel):
    seat_id: uuid.UUID
    section: str | None
    row_label: str | None
    seat_number: int | None
    category: str
    price: Decimal
    status: str

    model_config = {"from_attributes": True}


class EventResponse(BaseModel):
    event_id: uuid.UUID
    name: str
    description: str | None
    venue: str | None
    city: str | None
    event_date: datetime
    status: str
    total_seats: int
    available_seats: int

    model_config = {"from_attributes": True}


class CreateEventRequest(BaseModel):
    name: str
    description: str | None = None
    venue: str | None = None
    city: str | None = None
    event_date: datetime


class CreateSeatRequest(BaseModel):
    section: str | None = None
    row_label: str | None = None
    seat_number: int | None = None
    category: str = "STANDARD"
    price: Decimal
