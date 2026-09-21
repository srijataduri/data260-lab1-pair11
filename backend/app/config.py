from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    pair: int = 11
    port_base: int = 9110
    db_prefix: str = "p11"
    seed: int = 11
    city_set: str = "Santa Clara,Sunnyvale,Cupertino"
    database_url: str

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
    )

    @property
    def cities(self) -> list[str]:
        return [city.strip() for city in self.city_set.split(",")]


settings = Settings()