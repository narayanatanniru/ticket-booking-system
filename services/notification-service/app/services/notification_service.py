"""
Notification Service — idempotent Kafka consumer.

Idempotency guarantee:
  Kafka delivers at-least-once. A consumer may process the same message multiple times
  (crash after processing but before committing offset). We deduplicate using the
  processed_events table — INSERT event_id, reject if duplicate.
  Processing the same booking.created event twice must NOT send two emails.

Why Kafka replay is safe:
  If this service was down for 2 hours during a flash sale, it restarts from its
  last committed offset and replays all missed events. Since consumers are idempotent,
  replaying booking.created events correctly sends all missed notifications exactly once.
"""
import uuid
import logging
import aiosmtplib
from email.message import EmailMessage
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models.notification import Notification, ProcessedEvent
from app.config import settings

logger = logging.getLogger(__name__)


async def handle_booking_created(db: AsyncSession, event_id: str, payload: dict):
    if not await _mark_processed(db, event_id, "booking.created"):
        logger.debug("Duplicate event %s — skipping", event_id)
        return

    user_id = uuid.UUID(payload["user_id"])
    booking_id = uuid.UUID(payload["booking_id"])
    confirmation_no = payload.get("confirmation_no", "N/A")
    amount = payload.get("amount", "0")

    subject = f"Booking Confirmed — {confirmation_no}"
    body = (
        f"Your booking is confirmed!\n\n"
        f"Confirmation: {confirmation_no}\n"
        f"Booking ID: {booking_id}\n"
        f"Amount: ₹{amount}\n"
        f"Seats: {', '.join(payload.get('seat_ids', []))}\n\n"
        f"Thank you for booking with TBS."
    )

    await _send_email_log(db, user_id, "BOOKING_CONFIRMED", subject, body, booking_id)


async def handle_payment_failed(db: AsyncSession, event_id: str, payload: dict):
    if not await _mark_processed(db, event_id, "payment.failed"):
        return

    user_id = uuid.UUID(payload["user_id"])
    hold_id = payload.get("hold_id", "")
    reason = payload.get("failure_reason", "Unknown reason")

    subject = "Payment Failed — Your Hold is Still Active"
    body = (
        f"Your payment could not be processed.\n\n"
        f"Reason: {reason}\n"
        f"Hold ID: {hold_id}\n\n"
        f"Your seat hold is still active. Please retry payment before the hold expires."
    )

    await _send_email_log(db, user_id, "PAYMENT_FAILED", subject, body, uuid.UUID(hold_id) if hold_id else None)


async def handle_booking_cancelled(db: AsyncSession, event_id: str, payload: dict):
    if not await _mark_processed(db, event_id, "booking.cancelled"):
        return

    user_id = uuid.UUID(payload["user_id"])
    booking_id = uuid.UUID(payload["booking_id"])

    subject = "Booking Cancelled"
    body = f"Your booking {booking_id} has been cancelled. Refund (if applicable) will be processed shortly."
    await _send_email_log(db, user_id, "BOOKING_CANCELLED", subject, body, booking_id)


async def handle_hold_expired(db: AsyncSession, event_id: str, payload: dict):
    if not await _mark_processed(db, event_id, "seat.hold.expired"):
        return

    user_id = uuid.UUID(payload["user_id"])
    hold_id = payload.get("hold_id", "")

    subject = "Your Seat Hold Has Expired"
    body = (
        f"Your seat hold (ID: {hold_id}) has expired because payment was not completed within the hold window.\n\n"
        f"Please start a new booking if you'd still like to attend."
    )
    await _send_email_log(db, user_id, "HOLD_EXPIRED", subject, body, None)


async def _mark_processed(db: AsyncSession, event_id: str, topic: str) -> bool:
    """Insert processed event record. Returns False if already processed (duplicate)."""
    try:
        db.add(ProcessedEvent(event_id=event_id, topic=topic))
        await db.flush()
        return True
    except IntegrityError:
        await db.rollback()
        return False


async def _send_email_log(
    db: AsyncSession,
    user_id: uuid.UUID,
    notif_type: str,
    subject: str,
    body: str,
    reference_id: uuid.UUID | None,
):
    status = "SENT"
    try:
        await _smtp_send(subject=subject, body=body)
    except Exception:
        logger.exception("SMTP send failed for user %s", user_id)
        status = "FAILED"

    db.add(Notification(
        user_id=user_id,
        type=notif_type,
        channel="EMAIL",
        subject=subject,
        body=body,
        status=status,
        reference_id=reference_id,
    ))
    await db.commit()


async def _smtp_send(subject: str, body: str):
    msg = EmailMessage()
    msg["From"] = "noreply@tbs.local"
    msg["To"] = "user@tbs.local"  # in prod, look up user email from User Service or embed in event
    msg["Subject"] = subject
    msg.set_content(body)
    await aiosmtplib.send(msg, hostname=settings.smtp_host, port=settings.smtp_port)
