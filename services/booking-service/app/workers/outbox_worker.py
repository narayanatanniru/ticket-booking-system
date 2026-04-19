"""
Transactional Outbox Worker.

Polls outbox_events table for PENDING records and publishes them to Kafka.
Marks records PROCESSED after successful publish.

Why this pattern:
  You cannot atomically commit to PostgreSQL AND publish to Kafka in the same transaction.
  If the service crashes after DB commit but before Kafka publish, the event is lost.
  The outbox is written in the SAME DB transaction as the booking. This worker is separate —
  it reads from DB (durable) and publishes to Kafka (eventual). If it crashes mid-way,
  it restarts from PENDING records — safe because Kafka consumers are idempotent.
"""
import asyncio
import logging
from datetime import datetime, timezone
from sqlalchemy import select, update
from app.database import AsyncSessionLocal
from app.models.outbox import OutboxEvent
from app.kafka_client import publish
from app.config import settings

logger = logging.getLogger(__name__)

BATCH_SIZE = 50


async def run_outbox_worker():
    logger.info("Outbox worker started")
    while True:
        try:
            await _process_batch()
        except Exception:
            logger.exception("Outbox worker error")
        await asyncio.sleep(settings.outbox_poll_interval)


async def _process_batch():
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(OutboxEvent)
            .where(OutboxEvent.status == "PENDING")
            .order_by(OutboxEvent.created_at)
            .limit(BATCH_SIZE)
            .with_for_update(skip_locked=True)  # multiple workers can run safely
        )
        events = result.scalars().all()

        for event in events:
            try:
                await publish(event.event_type, key=str(event.aggregate_id), value=event.payload)
                event.status = "PROCESSED"
                event.processed_at = datetime.now(timezone.utc)
            except Exception:
                logger.exception("Failed to publish outbox event %s", event.id)
                event.status = "FAILED"

        if events:
            await db.commit()
            logger.debug("Outbox: processed %d events", len(events))
