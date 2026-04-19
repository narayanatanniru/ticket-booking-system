from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    redis_url: str
    kafka_bootstrap_servers: str
    stripe_secret_key: str = "sk_test_mock_key"
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    service_name: str = "payment-service"

    @property
    def mock_stripe(self) -> bool:
        return self.stripe_secret_key.startswith("sk_test_mock")

    class Config:
        env_file = ".env"


settings = Settings()
