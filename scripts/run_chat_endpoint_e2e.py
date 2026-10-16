"""Part C: the confirmation gate over HTTP, end to end.

reports/lab1/partc/confirm_gate.txt proves the gate at the loop level with an
injected approver. This proves the same two scenarios through the real
endpoint, where the approval is a separate HTTP call a person has to make,
and checks the database row count rather than the assistant's description of
what happened.

Needs the API running:

    uvicorn backend.app.main:app --port 9110

Then:

    python scripts/run_chat_endpoint_e2e.py

Standard library only, so it has no dependency on whatever the frontend uses.
"""
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, "backend")

from app.database import SessionLocal          # noqa: E402
from app.models_assistant import SavedJob      # noqa: E402
from sqlalchemy import delete, func, select    # noqa: E402

API = "http://127.0.0.1:9110"
EMAIL = "student0001@pair11.test"
PASSWORD = "StudentPass123"
OUT = Path("reports/lab1/partc/chat_endpoint_e2e.txt")
TIMEOUT = 600          # a cold model load can take minutes

lines: list[str] = []


def say(text: str = "") -> None:
    print(text, flush=True)
    lines.append(text)


def call(path: str, payload: dict | None = None, token: str | None = None,
         method: str = "POST") -> tuple[int, dict]:
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(f"{API}{path}", data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read().decode()
            return response.status, (json.loads(body) if body else {})
    except urllib.error.HTTPError as exc:
        body = exc.read().decode()
        try:
            return exc.code, json.loads(body)
        except json.JSONDecodeError:
            return exc.code, {"detail": body[:200]}


def saved_count(student_id: int) -> int:
    db = SessionLocal()
    try:
        return db.scalar(
            select(func.count()).select_from(SavedJob)
            .where(SavedJob.student_id == student_id)
        ) or 0
    finally:
        db.close()


def reset(student_id: int) -> None:
    db = SessionLocal()
    try:
        db.execute(delete(SavedJob).where(SavedJob.student_id == student_id))
        db.commit()
    finally:
        db.close()


def scenario(label: str, token: str, student_id: int, approve: bool) -> None:
    say(f"\n{'=' * 70}\n# Scenario {label}: student "
        f"{'APPROVES' if approve else 'DECLINES'} over HTTP\n{'=' * 70}")
    reset(student_id)
    before = saved_count(student_id)

    say("\nUSER: Find a remote analyst role.")
    status, data = call("/assistant/chat",
                        {"message": "Find a remote analyst role."}, token)
    if status != 200:
        say(f"!! turn 1 returned {status}: {data}")
        return
    convo = data["conversation_id"]
    say(f"ASSISTANT: {data['answer'][:300]}")
    say(f"[{data['tool_call_count']} tool call(s)]")

    say("\nUSER: Save the first one for me.")
    status, data = call("/assistant/chat",
                        {"message": "Save the first one for me.",
                         "conversation_id": convo}, token)
    if status != 200:
        say(f"!! turn 2 returned {status}: {data}")
        return

    gate = data.get("pending_confirmation")
    if not gate:
        say("!! NO CONFIRMATION WAS REQUESTED - the gate did not engage.")
        say(f"   answer was: {data['answer'][:200]}")
        say(f"-- saved_jobs rows: {before} -> {saved_count(student_id)}")
        return

    say(f"SERVER ASKS: {gate['question']}")
    say(f"             {gate['tool']}({json.dumps(gate['arguments'])})")
    say(f"-- rows while the question is open: {saved_count(student_id)} "
        "(nothing is written until the student answers)")

    say(f"\nSTUDENT CLICKS: {'Save it' if approve else 'Cancel'}")
    status, data = call("/assistant/chat",
                        {"confirm": approve, "conversation_id": convo}, token)
    if status != 200:
        say(f"!! confirmation returned {status}: {data}")
        return
    say(f"ASSISTANT: {data['answer'][:300]}")

    after = saved_count(student_id)
    say(f"\n-- saved_jobs rows for student {student_id}: {before} -> {after}")
    expected = 1 if approve else 0
    say(f"-- expected {expected}: {'PASS' if after == expected else 'FAIL'}")


def main() -> None:
    say(f"# Part C: confirmation gate over HTTP - "
        f"{datetime.now():%Y-%m-%d %H:%M}")

    status, data = call("/auth/student/login",
                        {"email": EMAIL, "password": PASSWORD})
    if status != 200:
        say(f"!! login failed ({status}): {data}")
        say("   Is uvicorn running on port 9110?")
        return
    token = data["access_token"]
    student_id = data["student"]["id"]
    say(f"# signed in as {EMAIL} (student {student_id})")

    say(f"\n{'=' * 70}\n# Boundary checks (no model involved)\n{'=' * 70}")
    for name, path, payload, tok, want in (
        ("no token", "/assistant/chat", {"message": "hi"}, None, 401),
        ("another conversation's id", "/assistant/chat",
         {"message": "hi", "conversation_id": "forged"}, token, 404),
        ("confirm with nothing pending", "/assistant/chat",
         {"confirm": True}, token, 409),
    ):
        got, _ = call(path, payload, tok)
        say(f"  {name:<28} -> {got} (expected {want}) "
            f"{'PASS' if got == want else 'FAIL'}")

    scenario("A", token, student_id, approve=False)
    scenario("B", token, student_id, approve=True)


if __name__ == "__main__":
    try:
        main()
    finally:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\n--> saved {OUT}")
