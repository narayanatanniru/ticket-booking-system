import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.kafka_consumer import run_consumer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    consumer_task = asyncio.create_task(run_consumer(), name="kafka-consumer")
    logger.info("Kafka consumer task started")
    yield
    consumer_task.cancel()


app = FastAPI(title="Notification Service", version="1.0.0", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "notification-service"}
