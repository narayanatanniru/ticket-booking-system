import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.routers import bookings, events, health
from app.kafka_client import stop_producer
from app.redis_client import close_redis
from app.workers.outbox_worker import run_outbox_worker
from app.workers.hold_expiry_worker import run_hold_expiry_worker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start background workers as asyncio tasks
    outbox_task = asyncio.create_task(run_outbox_worker(), name="outbox-worker")
    expiry_task = asyncio.create_task(run_hold_expiry_worker(), name="hold-expiry-worker")
    logger.info("Background workers started")

    yield

    outbox_task.cancel()
    expiry_task.cancel()
    await stop_producer()
    await close_redis()


app = FastAPI(title="Booking Service", version="1.0.0", lifespan=lifespan)
app.include_router(health.router)
app.include_router(bookings.router)
app.include_router(events.router)
