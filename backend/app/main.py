from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import events
from .applications import router as applications_router
from .auth import router as auth_router
from .config import settings
from .database import test_database_connection
from .jobs import router as jobs_router
from .profile import router as profile_router
from .student_search import router as student_search_router
from .routers.assistant import router as assistant_router


VALID_SERVICES = {
    "student",
    "company",
    "job",
    "application",
    "event",
    "assistant",
}


service = settings.service.strip().lower()

if service not in VALID_SERVICES:
    raise ValueError(
        f"Invalid SERVICE={settings.service!r}. "
        f"Expected one of: {sorted(VALID_SERVICES)}"
    )


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Handshake-style recruiting platform for DATA 260 Pair 11.",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Student service
if service == "student":
    app.include_router(auth_router)
    app.include_router(profile_router)


# Company service
elif service == "company":
    app.include_router(auth_router)
    app.include_router(student_search_router)


# Job service
elif service == "job":
    app.include_router(jobs_router)


# Application service
elif service == "application":
    app.include_router(applications_router)


# Event service
elif service == "event":
    app.include_router(events.router)


# Assistant service
elif service == "assistant":
    app.include_router(assistant_router)


@app.get("/health", tags=["system"])
def health() -> dict:
    return {
        "status": "ok",
        "service": settings.service,
        "service_port": settings.port,
        "pair": settings.pair,
        "port": settings.port_base,
        "database_prefix": settings.db_prefix,
        "seed": settings.seed,
        "cities": settings.cities,
    }


@app.get("/db-test", tags=["system"])
def database_test() -> dict:
    test_database_connection()
    return {
        "database": "connected",
    }