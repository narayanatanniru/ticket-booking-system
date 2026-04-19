"""
Hold Expiry Worker — PostgreSQL safety net.

Redis TTL (primary mechanism): hold:{seat_id} keys expire automatically.
This worker is the DB-level safety net that runs every 60 seconds.

Why dual mechanism?
  Redis TTL is fast but not guaranteed under failure (node crash, memory eviction).
  If Redis misses an expiry, seats remain HELD in PostgreSQL forever.
  This cron catches any holds that Redis missed, making expiry resilient.
  PostgreSQL is the source of truth — Redis is a performance cache.
"""
import asyncio
import logging
from datetime import datetime, timezone
from sqlalchemy import select, update, text
from app.database import AsyncSessionLocal
from app.models.hold import Hold
from app.models.seat import Seat
from app.models.outbox import OutboxEvent
from app.redis_client import increment_availability
from app.config import settings

logger = logging.getLogger(__name__)


async def run_hold_expiry_worker():
    logger.info("Hold expiry worker started")
    while True:
        await asyncio.sleep(settings.hold_expiry_interval)
        try:
            await _expire_holds()
        except Exception:
            logger.exception("Hold expiry worker error")


async def _expire_holds():
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as db:
        async with db.begin():
            # Find all active holds that have expired
            result = await db.execute(
                select(Hold)
                .where(Hold.status == "ACTIVE", Hold.expires_at < now)
                .with_for_update(skip_locked=True)
                .limit(100)
            )
            expired_holds = result.scalars().all()

            if not expired_holds:
                return

            for hold in expired_holds:
                hold.status = "EXPIRED"

                # Release seats back to AVAILABLE
                await db.execute(
                    update(Seat)
                    .where(Seat.seat_id.in_(hold.seat_ids), Seat.status == "HELD")
                    .values(status="AVAILABLE", held_by=None, hold_expires_at=None)
                )

                # Outbox event so notification service can inform user
                db.add(OutboxEvent(
                    aggregate_id=hold.hold_id,
                    event_type="seat.hold.expired",
                    payload={
                        "hold_id": str(hold.hold_id),
                        "user_id": str(hold.user_id),
                        "event_id": str(hold.event_id),
                        "seat_ids": [str(s) for s in hold.seat_ids],
                    },
                ))

            logger.info("Expired %d holds", len(expired_holds))

        # Update Redis availability counters — non-critical, outside transaction
        for hold in expired_holds:
            try:
                await increment_availability(str(hold.event_id), len(hold.seat_ids))
            except Exception:
                pass
