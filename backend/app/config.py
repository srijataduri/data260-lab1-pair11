from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "DATA 260 Pair 11 Handshake"

    pair: int = 11
    port_base: int = 9110
    service: str = "student"
    port: int = 9111

    db_prefix: str = "p11"
    seed: int = 11
    city_set: str = "Santa Clara,Sunnyvale,Cupertino"

    database_url: str

    mongo_uri: str | None = None
    mongo_db: str = "p11_handshake"
    kafka_bootstrap_servers: str = "p11-kafka:9092"
    kafka_topic_prefix: str = "p11."
    ollama_base_url: str | None = None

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