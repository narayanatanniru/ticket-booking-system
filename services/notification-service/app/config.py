from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    kafka_bootstrap_servers: str
    kafka_group_id: str = "notification-service-group"
    smtp_host: str = "mailhog"
    smtp_port: int = 1025
    service_name: str = "notification-service"

    class Config:
        env_file = ".env"


settings = Settings()
