import uuid
import json
import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.event import Event
from app.models.seat import Seat
from app.schemas.event import CreateEventRequest, CreateSeatRequest, EventResponse, SeatResponse
from app.redis_client import get_redis, set_seat_availability

logger = logging.getLogger(__name__)

EVENT_CACHE_TTL = 5  # 5 seconds — AP reads, tolerable staleness


async def list_events(db: AsyncSession, city: str | None = None) -> list[EventResponse]:
    # AP read: try Redis cache first
    redis = await get_redis()
    cache_key = f"events:list:{city or 'all'}"
    cached = await redis.get(cache_key)
    if cached:
        return [EventResponse(**e) for e in json.loads(cached)]

    query = select(Event).where(Event.status == "ON_SALE").order_by(Event.event_date)
    if city:
        query = query.where(Event.city == city)

    result = await db.execute(query.limit(100))
    events = result.scalars().all()
    response = [EventResponse.model_validate(e) for e in events]

    # Cache for 5 seconds — AP, stale is fine
    try:
        await redis.setex(cache_key, EVENT_CACHE_TTL, json.dumps([e.model_dump(mode="json") for e in response]))
    except Exception:
        pass

    return response


async def get_event(db: AsyncSession, event_id: uuid.UUID) -> EventResponse | None:
    result = await db.execute(select(Event).where(Event.event_id == event_id))
    event = result.scalar_one_or_none()
    if not event:
        return None
    return EventResponse.model_validate(event)


async def get_event_seats(db: AsyncSession, event_id: uuid.UUID) -> list[SeatResponse]:
    result = await db.execute(
        select(Seat).where(Seat.event_id == event_id).order_by(Seat.section, Seat.row_label, Seat.seat_number)
    )
    return [SeatResponse.model_validate(s) for s in result.scalars().all()]


async def create_event(db: AsyncSession, organiser_id: uuid.UUID, data: CreateEventRequest) -> EventResponse:
    event = Event(
        organiser_id=organiser_id,
        name=data.name,
        description=data.description,
        venue=data.venue,
        city=data.city,
        event_date=data.event_date,
        status="ON_SALE",
    )
    db.add(event)
    await db.commit()
    await db.refresh(event)
    return EventResponse.model_validate(event)


async def create_seats(
    db: AsyncSession, event_id: uuid.UUID, seats_data: list[CreateSeatRequest]
) -> list[SeatResponse]:
    seats = [
        Seat(
            event_id=event_id,
            section=s.section,
            row_label=s.row_label,
            seat_number=s.seat_number,
            category=s.category,
            price=s.price,
            status="AVAILABLE",
        )
        for s in seats_data
    ]
    for s in seats:
        db.add(s)

    # Update event available/total count
    result = await db.execute(select(Event).where(Event.event_id == event_id))
    event = result.scalar_one_or_none()
    if event:
        event.total_seats += len(seats)
        event.available_seats += len(seats)

    await db.commit()

    # Warm Redis availability cache
    try:
        await set_seat_availability(str(event_id), event.available_seats if event else len(seats))
    except Exception:
        pass

    return [SeatResponse.model_validate(s) for s in seats]
