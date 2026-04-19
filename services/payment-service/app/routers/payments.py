import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.payment import Payment
from app.schemas.payment import ProcessPaymentRequest, PaymentResponse
from app.services.payment_service import process_payment
from app.config import settings
from jose import jwt, JWTError

router = APIRouter(prefix="/api/v1/payments", tags=["payments"])
bearer = HTTPBearer()


def _decode(token: str) -> dict:
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return {}


async def current_user_id(creds: HTTPAuthorizationCredentials = Depends(bearer)) -> str:
    payload = _decode(creds.credentials)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    return payload["sub"]


@router.post("/process", response_model=PaymentResponse)
async def process(
    data: ProcessPaymentRequest,
    db: AsyncSession = Depends(get_db),
):
    # Internal service-to-service endpoint — not exposed externally via Nginx.
    # Booking service calls this directly within the Docker network.
    return await process_payment(db, data)


@router.get("/{payment_id}", response_model=PaymentResponse)
async def get_payment(
    payment_id: uuid.UUID,
    _: str = Depends(current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Payment).where(Payment.payment_id == payment_id))
    payment = result.scalar_one_or_none()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment not found")
    return PaymentResponse.model_validate(payment)
