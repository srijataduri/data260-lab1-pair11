"""Part C confirmation-gate evidence.

Three scenarios, all scripted so they are reproducible:
  C  read-only tools are not gated at all
  A  student declines  -> cancellation string, no row written, no retry
  B  student approves  -> row written

    python scripts/run_confirm_gate.py

Writes reports/lab1/partc/confirm_gate.txt
"""
import io
import sys
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

sys.path.insert(0, "backend")

from sqlalchemy import func, select

from app.assistant import confirm
from app.assistant.agent import run_assistant
from app.assistant.model_client import OllamaClient
from app.database import SessionLocal
from app.models_assistant import SavedJob

class Tee(io.StringIO):
    """Collect output for the report file AND show it live on screen."""

    def __init__(self, stream):
        super().__init__()
        self.stream = stream

    def write(self, text):
        self.stream.write(text)
        self.stream.flush()
        return super().write(text)

OUT = Path("reports/lab1/partc/confirm_gate.txt")
STUDENT_ID = 1

# NOTE: these queries avoid `category`, because the current seed data uses
# job domains there instead of the four employment types the assignment
# requires. Revisit once seed_data.py is fixed.
TURNS = [
    "Find a data analyst job in Sunnyvale.",
    "Save the first one for me.",
]


def saved_count(db) -> int:
    return db.scalar(
        select(func.count())
        .select_from(SavedJob)
        .where(SavedJob.student_id == STUDENT_ID)
    )


def reset_saved_jobs() -> None:
    """Make the script re-runnable: start from an empty saved list."""
    db = SessionLocal()
    try:
        db.query(SavedJob).filter(SavedJob.student_id == STUDENT_ID).delete()
        db.commit()
    finally:
        db.close()


def scenario(label: str, approve: bool) -> None:
    db = SessionLocal()
    client = OllamaClient()
    try:
        before = saved_count(db)
        confirm.set_approver(lambda name, args: approve)

        print(f"\n{'=' * 70}")
        print(f"# Scenario {label}: student "
              f"{'APPROVES' if approve else 'DECLINES'}")
        print("=" * 70)

        conversation = None
        save_attempts = 0
        for index, turn in enumerate(TURNS, start=1):
            print(f"\n## Turn {index}")
            print(f"USER: {turn}")
            result = run_assistant(
                turn,
                conversation=conversation,
                client=client,
                db=db,
                student_id=STUDENT_ID,
                auto_approve=False,          # the gate is live
            )
            print(f"ASSISTANT: {result.answer}")
            save_attempts += result.tool_calls_made.count("save_job_or_event")
            conversation = result.conversation

        after = saved_count(db)
        print(f"\n-- saved_jobs rows for student {STUDENT_ID}: "
              f"{before} -> {after}")
        print(f"-- save_job_or_event call attempts in this scenario: "
              f"{save_attempts}")
    finally:
        confirm.set_approver(None)
        db.close()


def read_only_tools_are_not_gated() -> None:
    print("# Scenario C: read-only tools are not gated")
    for tool in ("search_jobs", "get_job_details", "search_events",
                 "get_student_preferences"):
        approved, message = confirm.confirm_action(tool, {}, auto_approve=False)
        print(f"  {tool:<24} -> approved={approved} message={message!r}")
    approved, _ = confirm.confirm_action(
        "save_job_or_event",
        {"item_type": "job", "item_id": 1},
        auto_approve=True,
    )
    print(f"  save_job_or_event (auto)  -> approved={approved}")


if __name__ == "__main__":
    reset_saved_jobs()
    buffer = Tee(sys.__stdout__)
    try:
        with redirect_stdout(buffer):
            print(f"# Part C confirmation gate - {datetime.now():%Y-%m-%d %H:%M}")
            print(f"# model: {OllamaClient().model}\n")
            read_only_tools_are_not_gated()
            scenario("A", approve=False)
            scenario("B", approve=True)
    finally:
        text = buffer.getvalue()
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(text, encoding="utf-8")
    
        print(f"--> saved {OUT}")