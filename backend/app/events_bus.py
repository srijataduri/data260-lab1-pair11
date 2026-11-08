"""Kafka producer helper (Lab 2, Part 2).

Every message on every topic uses the same envelope:

    {"event_id": "...", "type": "application.created", "key": "1501",
     "trace_id": "...", "ts": "2026-11-07T22:00:00+00:00", "payload": {...}}

event_id  -> consumers use it to skip duplicates (failure case 1)
key       -> Kafka's message key: all events for one application go to the
             same partition, so they are processed in order
trace_id  -> follows one request through API -> Kafka -> worker (Part 6)
"""

import json
import uuid
from datetime import datetime, timezone

from confluent_kafka import KafkaException, Producer

from .config import settings
from .tracing import current_id

_producer: Producer | None = None


def _get_producer() -> Producer:
    global _producer
    if _producer is None:
        _producer = Producer(
            {
                "bootstrap.servers": settings.kafka_bootstrap_servers,
                "acks": "all",                 # broker confirms the write
                "enable.idempotence": True,    # no duplicates from producer retries
                "message.timeout.ms": 5000,    # give up after 5 s instead of hanging
            }
        )
    return _producer


def make_envelope(event_type: str, key, payload: dict, trace_id: str | None = None,
                  event_id: str | None = None) -> dict:
    return {
        "event_id": event_id or str(uuid.uuid4()),
        "type": event_type,
        "key": str(key),
        "trace_id": trace_id or current_id() or str(uuid.uuid4()),   # same trace as the request
        "ts": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
    }


def publish(event_type: str, key, payload: dict, trace_id: str | None = None,
            event_id: str | None = None) -> dict | None:
    """Publish one event. Called by the APIs AFTER their database write.

    Returns the envelope, or None if Kafka is unreachable. A Kafka outage must
    not turn a successful application/registration into a 500 for the user,
    so the error is logged and the request still succeeds.
    """
    envelope = make_envelope(event_type, key, payload, trace_id, event_id)
    topic = settings.kafka_topic_prefix + event_type
    try:
        producer = _get_producer()
        producer.produce(topic, key=envelope["key"], value=json.dumps(envelope, default=str))
        producer.flush(5)      # wait for the broker ack (a few ms locally)
    except (KafkaException, BufferError) as exc:
        print(f"[events_bus] could not publish {topic} key={envelope['key']}: {exc}")
        return None
    return envelope
