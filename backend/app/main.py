from fastapi import FastAPI

from .config import settings
from .database import test_database_connection


app = FastAPI(
    title="DATA 260 Pair 11 Handshake",
    version="0.1.0",
)


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "pair": settings.pair,
        "port": settings.port_base,
        "database_prefix": settings.db_prefix,
        "seed": settings.seed,
        "cities": settings.cities,
    }


@app.get("/db-test")
def database_test() -> dict:
    test_database_connection()
    return {"database": "connected"}