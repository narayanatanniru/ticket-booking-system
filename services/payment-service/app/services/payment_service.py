import uuid
import json
import logging
from decimal import Decimal
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.payment import Payment
from app.schemas.payment import ProcessPaymentRequest, PaymentResponse
from app.kafka_client import publish
from app.redis_client import get_redis
from app.config import settings

logger = logging.getLogger(__name__)

IDEMPOTENCY_TTL = 86400  # 24 hours


async def process_payment(db: AsyncSession, data: ProcessPaymentRequest) -> PaymentResponse:
    redis = await get_redis()

    # ── Idempotency check ───────────────────────────────────────────────────────
    # If client retries due to network timeout, return cached response — don't charge twice.
    cache_key = f"idempotency:payment:{data.idempotency_key}"
    cached = await redis.get(cache_key)
    if cached:
        cached_data = json.loads(cached)
        payment = await db.get(Payment, uuid.UUID(cached_data["payment_id"]))
        if payment:
            return PaymentResponse.model_validate(payment)

    # ── Check DB idempotency key (survives Redis failure) ───────────────────────
    existing = await db.execute(
        select(Payment).where(Payment.idempotency_key == data.idempotency_key)
    )
    existing_payment = existing.scalar_one_or_none()
    if existing_payment:
        cached_payload = {"payment_id": str(existing_payment.payment_id)}
        await redis.setex(cache_key, IDEMPOTENCY_TTL, json.dumps(cached_payload))
        return PaymentResponse.model_validate(existing_payment)

    # ── Charge via gateway (mock or real Stripe) ────────────────────────────────
    external_id, failure_reason = await _charge(data.amount, data.payment_method)
    status = "SUCCEEDED" if external_id else "FAILED"

    payment = Payment(
        hold_id=data.hold_id,
        user_id=data.user_id,
        amount=data.amount,
        currency=data.currency,
        external_id=external_id,
        idempotency_key=data.idempotency_key,
        status=status,
        failure_reason=failure_reason,
    )
    db.add(payment)
    await db.commit()
    await db.refresh(payment)

    # ── Publish event to Kafka ──────────────────────────────────────────────────
    topic = "payment.processed" if status == "SUCCEEDED" else "payment.failed"
    event_payload = {
        "payment_id": str(payment.payment_id),
        "hold_id": str(payment.hold_id),
        "user_id": str(payment.user_id),
        "amount": str(payment.amount),
        "currency": payment.currency,
        "status": payment.status,
        "external_id": payment.external_id,
    }
    try:
        await publish(topic, key=str(payment.payment_id), value=event_payload)
    except Exception:
        logger.warning("Kafka publish failed for payment %s — event may be delayed", payment.payment_id)

    # Cache idempotency response
    await redis.setex(cache_key, IDEMPOTENCY_TTL, json.dumps({"payment_id": str(payment.payment_id)}))

    return PaymentResponse.model_validate(payment)


async def _charge(amount: Decimal, payment_method: str) -> tuple[str | None, str | None]:
    if settings.mock_stripe:
        # Mock: treat payment_method "fail_test" as a declined card for testing
        if payment_method == "fail_test":
            return None, "Card declined (test)"
        return f"pi_mock_{uuid.uuid4().hex[:16]}", None

    # Real Stripe integration placeholder
    try:
        import stripe
        stripe.api_key = settings.stripe_secret_key
        intent = stripe.PaymentIntent.create(
            amount=int(amount * 100),
            currency="inr",
            payment_method=payment_method,
            confirm=True,
            automatic_payment_methods={"enabled": True, "allow_redirects": "never"},
        )
        return intent.id, None
    except Exception as exc:
        return None, str(exc)
