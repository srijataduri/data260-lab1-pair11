from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "DATA 260 Pair 11 Handshake"

    pair: int = 11
    port_base: int = 9110

    # Local development runs all routes in one process.
    # Individual Docker/Kubernetes services override these values.
    service: str = "all"
    port: int = 9110

    db_prefix: str = "p11"
    seed: int = 11
    city_set: str = "Santa Clara,Sunnyvale,Cupertino"

    # MySQL is used only by the one-time migration script.
    database_url: str = ""

    # MongoDB is the main application database.
    mongo_uri: str = "mongodb://localhost:27018"   # docker-compose.infra.yml maps p11-mongo to host port 27018
    mongo_db: str = "p11_handshake"

    # Assistant saves items through the student service.
    student_service_url: str = "http://localhost:9110"

    # Kafka settings.
    kafka_bootstrap_servers: str = "localhost:19092"
    kafka_topic_prefix: str = "p11."

    # Assistant model settings.
    ollama_base_url: str | None = None
    ollama_model: str = "qwen2.5:3b"

    # Authentication settings.
    jwt_secret: str = "pair11-local-secret"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    @property
    def cities(self) -> list[str]:
        return [
            city.strip()
            for city in self.city_set.split(",")
            if city.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()