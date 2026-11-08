"""Kafka failure cases (Lab 2, Part 2). Run while application_worker is running.

    python -m backend.workers.failure_tests duplicate   # case 1
    python -m backend.workers.failure_tests kill        # case 2 (publishes 1 event; you kill the worker)
    python -m backend.workers.failure_tests check-kill  # case 2, after the restart
    python -m backend.workers.failure_tests poison      # case 3

Each run also saves its output to reports/lab2/kafka/<case>.txt for the report.
"""

import json
import sys
import time
from pathlib import Path

from confluent_kafka import Producer

from backend.app.config import settings
from backend.app.events_bus import make_envelope
from backend.app.mongo import get_mongo

TOPIC = settings.kafka_topic_prefix + "application.created"
OUT_DIR = Path("reports/lab2/kafka")
STATE = OUT_DIR / ".kill_event_id"
lines: list[str] = []


def say(text: str = "") -> None:
    print(text, flush=True)
    lines.append(text)


def save(case: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"{case}.txt").write_text("\n".join(lines) + "\n")
    print(f"\n(saved to {OUT_DIR / (case + '.txt')})")


def send(producer: Producer, envelope_or_raw, key: str) -> None:
    value = envelope_or_raw if isinstance(envelope_or_raw, str) else json.dumps(envelope_or_raw)
    producer.produce(TOPIC, key=key, value=value)
    left = producer.flush(5)
    if left:
        sys.exit(f"could not deliver to {TOPIC} at {settings.kafka_bootstrap_servers} "
                 f"({left} message(s) still queued) - is p11-kafka running?")


def an_application() -> dict:
    return get_mongo().applications.find_one(sort=[("id", 1)], projection={"_id": 0})


def valid_event(app: dict) -> dict:
    return make_envelope("application.created", app["id"],
                         {"application_id": app["id"], "student_id": app["student_id"], "job_id": app["job_id"]})


def counts(event_id: str) -> tuple[int, int]:
    db = get_mongo()
    return db.notifications.count_documents({"_id": event_id}), db.processed_events.count_documents({"_id": event_id})


def wait_for(event_id: str, seconds: int = 20) -> tuple[int, int]:
    """Poll instead of a fixed sleep: the worker may need a moment."""
    for _ in range(seconds):
        n, p = counts(event_id)
        if p:
            time.sleep(1)          # let a duplicate copy arrive too
            return counts(event_id)
        time.sleep(1)
    say(f"(nothing processed after {seconds}s - is application_worker running?)")
    return counts(event_id)


def duplicate() -> None:
    producer = Producer({"bootstrap.servers": settings.kafka_bootstrap_servers})
    env = valid_event(an_application())
    say("Xu Wang | DATA 260 Lab 2 | Kafka failure case 1: duplicate event")
    say(f"publishing the SAME event twice: topic={TOPIC} key={env['key']} event_id={env['event_id']}")
    send(producer, env, env["key"])
    send(producer, env, env["key"])
    n, p = wait_for(env["event_id"])
    say(f"notifications with this event_id : {n}  (expected 1)")
    say(f"processed_events with this id   : {p}  (expected 1)")
    say("RESULT: " + ("PASS - no duplicate in the database" if (n, p) == (1, 1) else "FAIL"))
    save("case1_duplicate")


def kill() -> None:
    producer = Producer({"bootstrap.servers": settings.kafka_bootstrap_servers})
    env = valid_event(an_application())
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    STATE.write_text(env["event_id"])
    send(producer, env, env["key"])
    say("Xu Wang | DATA 260 Lab 2 | Kafka failure case 2: worker killed during processing")
    say(f"published event_id={env['event_id']} key={env['key']}")
    n, p = counts(env["event_id"])
    say(f"right after publish: notifications={n} processed_events={p}")
    save("case2_kill_before")


def check_kill() -> None:
    event_id = STATE.read_text().strip()
    n, p = counts(event_id)
    say("Xu Wang | DATA 260 Lab 2 | Kafka failure case 2: after restart")
    say(f"event_id={event_id}")
    say(f"notifications={n} processed_events={p}  (expected 1 and 1)")
    say("RESULT: " + ("PASS - event was reprocessed after restart, not lost, and not duplicated"
                      if (n, p) == (1, 1) else "FAIL"))
    save("case2_kill_after")


def poison() -> None:
    producer = Producer({"bootstrap.servers": settings.kafka_bootstrap_servers})
    app = an_application()
    bad_payload = make_envelope("application.created", 999999,
                                {"application_id": 999999, "student_id": 1, "job_id": 1})
    good = valid_event(app)
    say("Xu Wang | DATA 260 Lab 2 | Kafka failure case 3: poison message + DLQ")
    say("1) not JSON at all          -> expected: straight to p11.dlq, no retries")
    send(producer, "this is {not json", "poison")
    say(f"2) application 999999       -> expected: 3 attempts, then p11.dlq  (event_id={bad_payload['event_id'][:8]})")
    send(producer, bad_payload, bad_payload["key"])
    say(f"3) a normal event after them -> expected: processed OK          (event_id={good['event_id'][:8]})")
    send(producer, good, good["key"])
    n, p = wait_for(good["event_id"], seconds=30)
    say(f"normal event after the poison: notifications={n} processed_events={p}")
    say("RESULT: " + ("PASS - pipeline continued after the poison messages" if (n, p) == (1, 1) else "FAIL"))
    say("check the DLQ with:")
    say("  docker exec p11-kafka /opt/kafka/bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 "
        "--topic p11.dlq --from-beginning --timeout-ms 5000")
    save("case3_poison")


if __name__ == "__main__":
    cases = {"duplicate": duplicate, "kill": kill, "check-kill": check_kill, "poison": poison}
    if len(sys.argv) != 2 or sys.argv[1] not in cases:
        sys.exit(__doc__)
    cases[sys.argv[1]]()
