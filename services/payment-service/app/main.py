from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.routers import payments, health
from app.kafka_client import stop_producer
from app.redis_client import close_redis


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await stop_producer()
    await close_redis()


app = FastAPI(title="Payment Service", version="1.0.0", lifespan=lifespan)
app.include_router(health.router)
app.include_router(payments.router)
