from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    redis_url: str
    kafka_bootstrap_servers: str
    payment_service_url: str
    hold_ttl_seconds: int = 600
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    service_name: str = "booking-service"
    # Outbox worker poll interval in seconds
    outbox_poll_interval: int = 2
    # Hold expiry cron interval in seconds
    hold_expiry_interval: int = 60

    class Config:
        env_file = ".env"


settings = Settings()
