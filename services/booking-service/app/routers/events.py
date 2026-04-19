import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.event import EventResponse, SeatResponse, CreateEventRequest, CreateSeatRequest
from app.services.event_service import list_events, get_event, get_event_seats, create_event, create_seats
from app.config import settings
from jose import jwt, JWTError

router = APIRouter(prefix="/api/v1/events", tags=["events"])
bearer = HTTPBearer(auto_error=False)


def _optional_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> uuid.UUID | None:
    if not creds:
        return None
    try:
        payload = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return uuid.UUID(payload["sub"])
    except JWTError:
        return None


def _require_user(creds: HTTPAuthorizationCredentials = Depends(HTTPBearer())) -> uuid.UUID:
    try:
        payload = jwt.decode(creds.credentials, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return uuid.UUID(payload["sub"])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


@router.get("", response_model=list[EventResponse])
async def browse_events(
    city: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    # AP read: served from Redis cache (5s TTL), tolerates stale
    return await list_events(db, city=city)


@router.get("/{event_id}", response_model=EventResponse)
async def event_detail(event_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    event = await get_event(db, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event


@router.get("/{event_id}/seats", response_model=list[SeatResponse])
async def event_seats(event_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    return await get_event_seats(db, event_id)


@router.post("", response_model=EventResponse, status_code=201)
async def create(data: CreateEventRequest, user_id: uuid.UUID = Depends(_require_user), db: AsyncSession = Depends(get_db)):
    return await create_event(db, user_id, data)


@router.post("/{event_id}/seats", response_model=list[SeatResponse], status_code=201)
async def add_seats(
    event_id: uuid.UUID,
    seats: list[CreateSeatRequest],
    user_id: uuid.UUID = Depends(_require_user),
    db: AsyncSession = Depends(get_db),
):
    return await create_seats(db, event_id, seats)
