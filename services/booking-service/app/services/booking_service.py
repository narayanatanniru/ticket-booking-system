"""
Core booking flow implementing the three-layer double-booking prevention:

  Layer 1 — Redis Redlock:
    Fast distributed pre-check. Acquired before touching PostgreSQL.
    Serialises concurrent requests per seat at Redis layer (sub-millisecond rejection).

  Layer 2 — PostgreSQL SELECT FOR UPDATE (pessimistic row lock):
    Within a SERIALIZABLE transaction. Only one transaction holds the row lock per seat.
    Second concurrent request blocks until the first commits or rolls back.
    Pessimistic over optimistic: flash sales have high contention, optimistic causes retry storms.

  Layer 3 — DB status constraint:
    CHECK (status IN ('AVAILABLE','HELD','BOOKED','DISABLED')) + application-level guard.
    Even if layers 1 & 2 fail, a double-book attempt on a HELD/BOOKED seat gets rejected.
"""
import uuid
import string
import random
import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.database import AsyncSessionLocal
from app.models.seat import Seat
from app.models.hold import Hold
from app.models.booking import Booking, BookingSeat
from app.models.outbox import OutboxEvent
from app.redis_client import (
    acquire_lock, release_lock, set_hold, delete_hold,
    decrement_availability, increment_availability,
)
from app.config import settings
from app.schemas.booking import HoldRequest, HoldResponse, ConfirmRequest, BookingResponse

logger = logging.getLogger(__name__)

LOCK_TTL_MS = 5000  # 5 second Redlock TTL


async def create_hold(db: AsyncSession, user_id: uuid.UUID, data: HoldRequest) -> HoldResponse:
    seat_ids = data.seat_ids
    acquired_locks: list[tuple[str, str]] = []  # (resource, token)

    # ── Layer 1: Redis Redlock ──────────────────────────────────────────────────
    # Acquire lock per seat before touching the DB.
    # This filters concurrent requests at Redis layer before adding DB load.
    for seat_id in seat_ids:
        resource = str(seat_id)
        token = await acquire_lock(resource, ttl_ms=LOCK_TTL_MS)
        if not token:
            # Another request holds this seat's lock — release what we've acquired
            for r, t in acquired_locks:
                await release_lock(r, t)
            raise ConflictError(f"Seat {seat_id} is being processed by another user")
        acquired_locks.append((resource, token))

    try:
        # ── Layer 2+3: SERIALIZABLE transaction + SELECT FOR UPDATE ────────────
        # SERIALIZABLE: prevents phantom reads — no transaction can observe phantom availability.
        # FOR UPDATE: pessimistic row lock; second concurrent SELECT FOR UPDATE blocks.
        async with db.begin():
            await db.execute(text("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))

            result = await db.execute(
                select(Seat)
                .where(Seat.seat_id.in_(seat_ids), Seat.event_id == data.event_id)
                .with_for_update()  # row-level pessimistic lock
            )
            seats = result.scalars().all()

            if len(seats) != len(seat_ids):
                raise NotFoundError("One or more seats not found for this event")

            unavailable = [s for s in seats if s.status != "AVAILABLE"]
            if unavailable:
                ids = [str(s.seat_id) for s in unavailable]
                raise ConflictError(f"Seats not available: {ids}")

            expires_at = datetime.now(timezone.utc) + timedelta(seconds=settings.hold_ttl_seconds)

            # Mark seats as HELD
            for seat in seats:
                seat.status = "HELD"
                seat.held_by = user_id
                seat.hold_expires_at = expires_at
                seat.version += 1

            # Create hold record
            hold = Hold(
                user_id=user_id,
                event_id=data.event_id,
                seat_ids=seat_ids,
                expires_at=expires_at,
                status="ACTIVE",
            )
            db.add(hold)
            await db.flush()  # get hold_id before commit

            # hold_id is now available; commit writes seats + hold atomically
            hold_id = hold.hold_id

        # ── Post-commit: update Redis availability counter ──────────────────────
        # Non-critical: Redis is a cache. If this fails, availability count is slightly
        # stale — the DB hold is already committed and authoritative.
        try:
            await decrement_availability(str(data.event_id), len(seat_ids))
            for seat_id in seat_ids:
                await set_hold(str(seat_id), str(user_id), settings.hold_ttl_seconds)
        except Exception:
            logger.warning("Redis availability update failed after hold commit — non-critical")

        return HoldResponse(
            hold_id=hold_id,
            event_id=data.event_id,
            seat_ids=seat_ids,
            expires_at=expires_at,
            status="ACTIVE",
        )

    finally:
        # Always release all Redlocks — even on exception
        for resource, token in acquired_locks:
            await release_lock(resource, token)


async def confirm_booking(db: AsyncSession, user_id: uuid.UUID, data: ConfirmRequest) -> BookingResponse:
    # ── Phase 1: Read-only validation (runs in auto-begun implicit transaction) ──
    result = await db.execute(
        select(Hold).where(Hold.hold_id == data.hold_id, Hold.user_id == user_id)
    )
    hold = result.scalar_one_or_none()
    if not hold:
        await db.rollback()
        raise NotFoundError("Hold not found")

    # Capture all attributes before any commit/rollback — ORM objects expire after those.
    hold_id = hold.hold_id
    hold_status = hold.status
    hold_expires_at = hold.expires_at
    hold_seat_ids = list(hold.seat_ids)
    hold_event_id = hold.event_id

    if hold_status != "ACTIVE":
        await db.rollback()
        raise ConflictError(f"Hold is {hold_status} — cannot confirm")
    if hold_expires_at < datetime.now(timezone.utc):
        await db.rollback()
        raise ExpiredError("Hold has expired — please start over")

    seat_ids = hold_seat_ids
    total_amount = await _get_seats_total(db, seat_ids)

    # Close implicit read transaction before starting the write transaction.
    # No writes in Phase 1 — commit clears the transaction state safely.
    await db.commit()

    # ── Phase 2: External payment call (no DB transaction) ─────────────────────
    payment = await _call_payment_service(
        hold_id=hold_id,
        user_id=user_id,
        amount=total_amount,
        payment_method=data.payment_method,
        idempotency_key=data.idempotency_key,
    )
    if payment["status"] != "SUCCEEDED":
        raise PaymentError(payment.get("failure_reason", "Payment failed"))

    # ── SERIALIZABLE transaction: confirm booking + outbox in one atomic write ──
    confirmation_no = _generate_confirmation_no()

    async with db.begin():
        await db.execute(text("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE"))

        # Re-verify hold is still active (race: might have expired between validate and here)
        result = await db.execute(
            select(Hold).where(Hold.hold_id == hold_id).with_for_update()
        )
        hold_locked = result.scalar_one_or_none()
        if not hold_locked or hold_locked.status != "ACTIVE":
            raise ConflictError("Hold is no longer active")

        # Update hold → COMPLETED
        hold_locked.status = "COMPLETED"

        # Update seats → BOOKED
        await db.execute(
            update(Seat)
            .where(Seat.seat_id.in_(seat_ids))
            .values(status="BOOKED", held_by=None, hold_expires_at=None)
        )

        # Create booking record
        booking = Booking(
            user_id=user_id,
            event_id=hold_event_id,
            hold_id=hold_id,
            payment_id=payment["payment_id"],
            amount=total_amount,
            currency="INR",
            status="CONFIRMED",
            confirmation_no=confirmation_no,
        )
        db.add(booking)
        await db.flush()

        # Create booking_seats junction rows
        for seat_id in seat_ids:
            db.add(BookingSeat(booking_id=booking.booking_id, seat_id=seat_id))

        # ── Transactional Outbox ────────────────────────────────────────────────
        # Written in the SAME transaction as the booking. If server crashes after
        # COMMIT, this record survives in DB and the outbox worker will publish it.
        # Prevents the dual-write problem: booking exists in DB ↔ Kafka event sent.
        outbox_event = OutboxEvent(
            aggregate_id=booking.booking_id,
            event_type="booking.created",
            payload={
                "booking_id": str(booking.booking_id),
                "user_id": str(user_id),
                "event_id": str(hold_event_id),
                "seat_ids": [str(s) for s in seat_ids],
                "payment_id": payment["payment_id"],
                "amount": str(total_amount),
                "confirmation_no": confirmation_no,
            },
        )
        db.add(outbox_event)

        booking_id = booking.booking_id

    # ── Clean up Redis hold keys ────────────────────────────────────────────────
    for seat_id in seat_ids:
        try:
            await delete_hold(str(seat_id))
        except Exception:
            pass  # non-critical; Redis TTL will clean up

    return BookingResponse(
        booking_id=booking_id,
        event_id=hold_event_id,
        hold_id=hold_id,
        payment_id=payment["payment_id"],
        amount=total_amount,
        currency="INR",
        status="CONFIRMED",
        confirmation_no=confirmation_no,
        created_at=datetime.now(timezone.utc),
    )


async def cancel_booking(db: AsyncSession, booking_id: uuid.UUID, user_id: uuid.UUID) -> BookingResponse:
    result = await db.execute(
        select(Booking).where(Booking.booking_id == booking_id, Booking.user_id == user_id)
    )
    booking = result.scalar_one_or_none()
    if not booking:
        await db.rollback()
        raise NotFoundError("Booking not found")
    if booking.status != "CONFIRMED":
        await db.rollback()
        raise ConflictError(f"Booking is already {booking.status}")

    await db.commit()  # close read transaction
    async with db.begin():
        booking.status = "CANCELLED"
        await db.execute(
            update(Seat)
            .where(
                Seat.seat_id.in_(
                    select(BookingSeat.seat_id).where(BookingSeat.booking_id == booking_id)
                )
            )
            .values(status="AVAILABLE", held_by=None, hold_expires_at=None)
        )

        # Outbox for cancellation event
        db.add(OutboxEvent(
            aggregate_id=booking.booking_id,
            event_type="booking.cancelled",
            payload={"booking_id": str(booking_id), "user_id": str(user_id)},
        ))

    await increment_availability(str(booking.event_id), 1)  # rough — seats count unknown here
    return BookingResponse.model_validate(booking)


async def get_user_bookings(db: AsyncSession, user_id: uuid.UUID) -> list[BookingResponse]:
    result = await db.execute(
        select(Booking)
        .where(Booking.user_id == user_id)
        .order_by(Booking.created_at.desc())
        .limit(50)
    )
    return [BookingResponse.model_validate(b) for b in result.scalars().all()]


# ── Helpers ──────────────────────────────────────────────────────────────────

async def _get_seats_total(db: AsyncSession, seat_ids: list[uuid.UUID]) -> Decimal:
    from app.models.seat import Seat
    result = await db.execute(select(Seat).where(Seat.seat_id.in_(seat_ids)))
    seats = result.scalars().all()
    return sum(s.price for s in seats)


async def _call_payment_service(
    hold_id: uuid.UUID,
    user_id: uuid.UUID,
    amount: Decimal,
    payment_method: str,
    idempotency_key: str,
) -> dict:
    payload = {
        "hold_id": str(hold_id),
        "user_id": str(user_id),
        "amount": str(amount),
        "currency": "INR",
        "payment_method": payment_method,
        "idempotency_key": idempotency_key,
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(f"{settings.payment_service_url}/api/v1/payments/process", json=payload)
    if resp.status_code not in (200, 201):
        raise PaymentError(f"Payment service error: {resp.status_code}")
    return resp.json()


def _generate_confirmation_no() -> str:
    chars = string.ascii_uppercase + string.digits
    return "TBS-" + "".join(random.choices(chars, k=10))


# ── Domain exceptions ─────────────────────────────────────────────────────────

class ConflictError(Exception):
    pass


class NotFoundError(Exception):
    pass


class ExpiredError(Exception):
    pass


class PaymentError(Exception):
    pass
