import asyncio
import json
import logging
from aiokafka import AIOKafkaConsumer
from app.config import settings
from app.database import AsyncSessionLocal
from app.services.notification_service import (
    handle_booking_created,
    handle_payment_failed,
    handle_booking_cancelled,
    handle_hold_expired,
)

logger = logging.getLogger(__name__)

TOPICS = [
    "booking.created",
    "payment.failed",
    "booking.cancelled",
    "seat.hold.expired",
]

HANDLERS = {
    "booking.created": handle_booking_created,
    "payment.failed": handle_payment_failed,
    "booking.cancelled": handle_booking_cancelled,
    "seat.hold.expired": handle_hold_expired,
}


async def run_consumer():
    consumer = AIOKafkaConsumer(
        *TOPICS,
        bootstrap_servers=settings.kafka_bootstrap_servers,
        group_id=settings.kafka_group_id,
        auto_offset_reset="earliest",
        enable_auto_commit=True,
        auto_commit_interval_ms=1000,
        value_deserializer=lambda v: json.loads(v.decode("utf-8")),
        key_deserializer=lambda k: k.decode("utf-8") if k else None,
    )

    await consumer.start()
    logger.info("Notification consumer started, subscribed to %s", TOPICS)

    try:
        async for msg in consumer:
            topic = msg.topic
            # Use message key as event_id for deduplication; fall back to offset
            event_id = msg.key or f"{topic}:{msg.partition}:{msg.offset}"
            payload = msg.value

            handler = HANDLERS.get(topic)
            if not handler:
                continue

            try:
                async with AsyncSessionLocal() as db:
                    await handler(db, event_id, payload)
            except Exception:
                logger.exception("Error handling event %s on topic %s", event_id, topic)
    finally:
        await consumer.stop()
