"""Shared consumer loop for all Kafka workers (Lab 2, Part 2).

The three required failure cases are handled here, once, for every worker:

  1. Duplicate event   -> processed_events has a unique _id = event_id.
                          A second copy is detected and skipped.
  2. Worker killed     -> enable.auto.commit is OFF. The offset is committed
                          only AFTER the database write. Killed before the
                          commit -> the message is delivered again on restart
                          (reprocessed, not lost), and the handler's writes are
                          idempotent, so reprocessing is harmless.
  3. Poison message    -> bad JSON / bad envelope goes straight to p11.dlq.
                          A handler error is retried MAX_ATTEMPTS times, then
                          the message goes to p11.dlq. Either way the offset is
                          committed, so the next message is processed.
"""

import json
import os
import time
from datetime import datetime, timezone
from typing import Callable

from confluent_kafka import Consumer, KafkaError, Producer
from pymongo.errors import DuplicateKeyError

from backend.app.config import settings
from backend.app.mongo import get_mongo
from backend.app.tracing import add_remote_span

MAX_ATTEMPTS = 3
BACKOFF_SECONDS = [0.5, 1.0]          # waits between attempt 1->2 and 2->3
REQUIRED_FIELDS = {"event_id", "type", "key", "trace_id", "payload"}
# Kill test only: pause inside the handler so there is time to kill the worker
SLOW_SECONDS = float(os.environ.get("WORKER_SLOW_SECONDS", "0"))

Handler = Callable[[dict], str]       # takes the envelope, returns a log line


class PoisonMessage(Exception):
    """The message can never succeed (bad format). Do not retry it."""


def log(worker: str, text: str) -> None:
    print(f"{datetime.now().strftime('%H:%M:%S')} [{worker}] {text}", flush=True)


def _parse(raw: bytes) -> dict:
    try:
        envelope = json.loads(raw)
    except (TypeError, ValueError) as exc:
        raise PoisonMessage(f"not valid JSON: {exc}")
    if not isinstance(envelope, dict) or not REQUIRED_FIELDS <= envelope.keys():
        raise PoisonMessage(f"missing envelope fields: {sorted(REQUIRED_FIELDS - set(envelope or {}))}")
    return envelope


def _send_to_dlq(producer: Producer, msg, error: str, attempts: int, worker: str) -> None:
    dead = {
        "original_topic": msg.topic(),
        "partition": msg.partition(),
        "offset": msg.offset(),
        "key": msg.key().decode() if msg.key() else None,
        "value": msg.value().decode(errors="replace") if msg.value() else None,
        "error": error,
        "attempts": attempts,
        "worker": worker,
        "failed_at": datetime.now(timezone.utc).isoformat(),
    }
    producer.produce(settings.kafka_topic_prefix + "dlq", key=dead["key"], value=json.dumps(dead))
    producer.flush(5)


def run_worker(worker: str, topics: list[str], handler: Handler) -> None:
    print(f"Xu Wang | DATA 260 Lab 2 | {worker}", flush=True)
    db = get_mongo()
    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": worker,
            "enable.auto.commit": False,      # failure case 2: we commit ourselves
            "auto.offset.reset": "earliest",
            "session.timeout.ms": 10000,      # a killed worker's partitions move after ~10 s
        }
    )
    producer = Producer({"bootstrap.servers": settings.kafka_bootstrap_servers})
    full_topics = [settings.kafka_topic_prefix + t for t in topics]
    consumer.subscribe(full_topics)
    log(worker, f"subscribed to {full_topics}")

    try:
        while True:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() != KafkaError._PARTITION_EOF:
                    log(worker, f"kafka error: {msg.error()}")
                continue

            where = f"{msg.topic()}[{msg.partition()}]@{msg.offset()}"

            # --- failure case 3a: unreadable message -> DLQ, no retries
            try:
                envelope = _parse(msg.value())
            except PoisonMessage as exc:
                _send_to_dlq(producer, msg, str(exc), 0, worker)
                consumer.commit(message=msg, asynchronous=False)
                log(worker, f"{where} POISON -> p11.dlq ({exc})")
                continue

            event_id = envelope["event_id"]
            tag = f"{where} {envelope['type']} key={envelope['key']} event_id={event_id[:8]} trace={envelope['trace_id'][:8]}"

            # --- failure case 1: same event_id seen before -> skip
            if db.processed_events.find_one({"_id": event_id}, {"_id": 1}):
                consumer.commit(message=msg, asynchronous=False)
                log(worker, f"{tag} DUPLICATE skipped")
                continue

            # Part 6 tracing: how long the event sat in Kafka before this worker took it
            try:
                queued_ms = (datetime.now(timezone.utc) - datetime.fromisoformat(envelope["ts"])).total_seconds() * 1000
            except (KeyError, ValueError):
                queued_ms = None
            processing_started = time.perf_counter()

            # --- bounded retries; failure case 3b: still failing -> DLQ
            error = None
            for attempt in range(1, MAX_ATTEMPTS + 1):
                try:
                    if SLOW_SECONDS:
                        log(worker, f"{tag} processing... (sleeping {SLOW_SECONDS}s, kill me now)")
                        time.sleep(SLOW_SECONDS)
                    result = handler(envelope)
                    error = None
                    break
                except PoisonMessage as exc:
                    error = str(exc)
                    break                       # will never succeed: don't retry
                except Exception as exc:        # noqa: BLE001 - any handler error is retried
                    error = f"{type(exc).__name__}: {exc}"
                    log(worker, f"{tag} attempt {attempt}/{MAX_ATTEMPTS} failed: {error}")
                    if attempt < MAX_ATTEMPTS:
                        time.sleep(BACKOFF_SECONDS[attempt - 1])

            if error:
                _send_to_dlq(producer, msg, error, attempt, worker)
                consumer.commit(message=msg, asynchronous=False)
                log(worker, f"{tag} FAILED after {attempt} attempt(s) -> p11.dlq")
                continue

            # --- success: remember the event, THEN commit the offset (case 2)
            try:
                db.processed_events.insert_one(
                    {"_id": event_id, "type": envelope["type"], "worker": worker,
                     "trace_id": envelope["trace_id"], "processed_at": datetime.now(timezone.utc)}
                )
            except DuplicateKeyError:
                pass                            # reprocessed after a crash: already recorded
            consumer.commit(message=msg, asynchronous=False)
            if queued_ms is not None:
                add_remote_span(envelope["trace_id"], "queue_wait", queued_ms, on=f"kafka {msg.topic()}")
            add_remote_span(envelope["trace_id"], "worker", (time.perf_counter() - processing_started) * 1000,
                            worker=worker, event=envelope["type"])
            log(worker, f"{tag} OK {result}")
    except KeyboardInterrupt:
        log(worker, "stopping")
    finally:
        consumer.close()
