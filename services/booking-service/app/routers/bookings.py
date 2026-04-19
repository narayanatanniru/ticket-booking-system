import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.booking import Booking
from app.schemas.booking import HoldRequest, HoldResponse, ConfirmRequest, BookingResponse
from app.services.booking_service import (
    create_hold, confirm_booking, cancel_booking, get_user_bookings,
    ConflictError, NotFoundError, ExpiredError, PaymentError,
)
from app.config import settings
from jose import jwt, JWTError

router = APIRouter(prefix="/api/v1/bookings", tags=["bookings"])
bearer = HTTPBearer()


def _decode(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return {}


async def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> uuid.UUID:
    payload = _decode(creds.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    return uuid.UUID(payload["sub"])


@router.post("/hold", response_model=HoldResponse)
async def hold(
    data: HoldRequest,
    user_id: uuid.UUID = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await create_hold(db, user_id, data)
    except ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/confirm", response_model=BookingResponse)
async def confirm(
    data: ConfirmRequest,
    user_id: uuid.UUID = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await confirm_booking(db, user_id, data)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ExpiredError as e:
        raise HTTPException(status_code=410, detail=str(e))
    except PaymentError as e:
        raise HTTPException(status_code=402, detail=str(e))


@router.delete("/{booking_id}", response_model=BookingResponse)
async def cancel(
    booking_id: uuid.UUID,
    user_id: uuid.UUID = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        return await cancel_booking(db, booking_id, user_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ConflictError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("/me", response_model=list[BookingResponse])
async def my_bookings(
    user_id: uuid.UUID = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    return await get_user_bookings(db, user_id)


@router.get("/{booking_id}", response_model=BookingResponse)
async def get_booking(
    booking_id: uuid.UUID,
    user_id: uuid.UUID = Depends(current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Booking).where(Booking.booking_id == booking_id, Booking.user_id == user_id)
    )
    booking = result.scalar_one_or_none()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return BookingResponse.model_validate(booking)
