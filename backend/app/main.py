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
from .saved_items import router as saved_items_router


VALID_SERVICES = {
    "all",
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


@app.middleware("http")
async def trace_requests(request, call_next):
    """Lab 2, Part 6: one trace per request; X-Trace-Id in and out; one log line."""
    from . import tracing

    incoming = request.headers.get("x-trace-id")
    trace, token = tracing.start(incoming, f"{request.method} {request.url.path}")
    status, error = 500, None
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Trace-Id"] = trace.trace_id
        return response
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"[:200]
        raise
    finally:
        print(f"[trace {trace.trace_id[:8]}] {request.method} {request.url.path} -> {status} "
              f"{trace.elapsed_ms():.0f} ms, {len(trace.spans)} spans", flush=True)
        if request.url.path.startswith("/assistant") or incoming:
            tracing.save(trace, status=status, error=error, service=settings.app_name)
        tracing.finish(token)


@app.on_event("startup")
async def _thread_pool_size() -> None:
    """Lab 2, Part 6 (load test): sync endpoints, their dependencies and the
    response validation each need a worker thread, and AnyIO allows only 40.
    At 50 concurrent assistant users every thread was held by a request
    waiting on the assistant lock, so finished answers waited up to ~80 s for
    a free thread before they could be sent. 200 threads covers the load test."""
    import anyio.to_thread

    anyio.to_thread.current_default_thread_limiter().total_tokens = 200


@app.on_event("startup")
def _mongo_setup() -> None:
    """Lab 2: create indexes (incl. TTL for sessions/conversations) and seed assistant rules."""
    from .assistant.memory import ensure_rules
    from .mongo import ensure_indexes

    ensure_indexes()
    ensure_rules()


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


if service in {"all", "student"}:
    app.include_router(auth_router)
    app.include_router(profile_router)
    app.include_router(saved_items_router)


if service in {"all", "company"}:
    app.include_router(auth_router)
    app.include_router(student_search_router)


if service in {"all", "job"}:
    app.include_router(jobs_router)


if service in {"all", "application"}:
    app.include_router(applications_router)


if service in {"all", "event"}:
    app.include_router(events.router)


if service in {"all", "assistant"}:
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
    