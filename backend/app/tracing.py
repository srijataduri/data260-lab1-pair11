"""Request tracing (Lab 2, Part 6).

Every request gets a trace_id (taken from the X-Trace-Id header if a caller
already started a trace, else a new one). It is
  - returned in the X-Trace-Id response header and printed in the log line,
  - sent on to other services in the X-Trace-Id header (assistant -> student),
  - put into every Kafka envelope (events_bus.publish uses it by default),
  - picked up by the workers, which add their queue-wait / processing time.

Stages recorded per trace (field "spans"):
  queue_wait       waiting for the assistant lock (one model) or in Kafka
  model_inference  each Ollama call
  tool_execution   each tool call (includes the DB queries it makes)
  db_query         every MongoDB command, timed by pymongo's command monitoring
  http_call        calls to other services
  worker           a Kafka worker processing an event of this trace

Assistant requests (and any request that arrived with an X-Trace-Id) are
saved to the `traces` collection; ordinary CRUD requests are only logged,
so a load test does not fill the database with traces.
"""

from __future__ import annotations

import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

from pymongo import monitoring

_current: ContextVar["Trace | None"] = ContextVar("trace", default=None)


class Trace:
    def __init__(self, trace_id: str | None = None, name: str = ""):
        self.trace_id = trace_id or str(uuid.uuid4())
        self.name = name
        self.started = time.perf_counter()
        self.started_at = datetime.now(timezone.utc)
        self.spans: list[dict[str, Any]] = []

    def add(self, stage: str, ms: float, started: float | None = None, **attrs) -> None:
        offset = ((started or time.perf_counter()) - self.started) * 1000
        self.spans.append({"stage": stage, "ms": round(ms, 2), "at_ms": round(offset, 1), **attrs})

    def elapsed_ms(self) -> float:
        return (time.perf_counter() - self.started) * 1000


def current() -> Trace | None:
    return _current.get()


def current_id() -> str | None:
    trace = _current.get()
    return trace.trace_id if trace else None


def start(trace_id: str | None = None, name: str = "") -> tuple[Trace, Any]:
    trace = Trace(trace_id, name)
    return trace, _current.set(trace)


def finish(token) -> None:
    _current.reset(token)


@contextmanager
def span(stage: str, **attrs):
    """Time a block and add it to the current trace (no-op outside a trace)."""
    trace = _current.get()
    t0 = time.perf_counter()
    error = None
    try:
        yield
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"[:200]
        raise
    finally:
        if trace is not None:
            if error:
                attrs["error"] = error
            trace.add(stage, (time.perf_counter() - t0) * 1000, t0, **attrs)


# ------------------------------------------------- MongoDB command timing

class _DbListener(monitoring.CommandListener):
    """pymongo calls this for every command, in the thread that ran it,
    so the current trace (a ContextVar) is visible here."""

    def started(self, event):
        pass

    def succeeded(self, event):
        trace = _current.get()
        if trace is not None and event.command_name not in {"endSessions", "hello", "isMaster"}:
            trace.add("db_query", event.duration_micros / 1000, command=event.command_name)

    def failed(self, event):
        trace = _current.get()
        if trace is not None:
            trace.add("db_query", event.duration_micros / 1000, command=event.command_name, error="failed")


DB_LISTENER = _DbListener()


# ------------------------------------------------- saving

def save(trace: Trace, **fields) -> None:
    """Upsert, so a worker that finished first and this request do not clash."""
    from .mongo import get_mongo

    token = _current.set(None)                     # don't trace our own write
    try:
        get_mongo().traces.update_one(
            {"trace_id": trace.trace_id},
            {"$set": {"name": trace.name, "started_at": trace.started_at,
                      "total_ms": round(trace.elapsed_ms(), 1), **fields},
             "$push": {"spans": {"$each": trace.spans}}},
            upsert=True,
        )
    finally:
        _current.reset(token)


def add_remote_span(trace_id: str, stage: str, ms: float, **attrs) -> None:
    """Used by Kafka workers: append a span to a trace started by an API."""
    from .mongo import get_mongo

    get_mongo().traces.update_one(
        {"trace_id": trace_id},
        {"$push": {"spans": {"stage": stage, "ms": round(ms, 2), **attrs}}},
        upsert=True,
    )
