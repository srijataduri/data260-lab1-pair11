"""Run one assistant turn from the command line.

    python scripts/run_once.py "Find an internship in my city."
    python scripts/run_once.py --student 3 "Find a remote data science internship."
"""
import argparse, sys
sys.path.insert(0, "backend")

from app.assistant.agent import run_assistant
from app.assistant.model_client import OllamaClient
from app.database import SessionLocal

parser = argparse.ArgumentParser()
parser.add_argument("message")
parser.add_argument("--student", type=int, default=1)
parser.add_argument("--auto-approve", action="store_true")
args = parser.parse_args()

db = SessionLocal()
try:
    result = run_assistant(
        args.message,
        conversation=None,
        client=OllamaClient(),
        db=db,
        student_id=args.student,
        auto_approve=args.auto_approve,
    )
finally:
    db.close()

print("\n--- answer ---")
print(result.answer)
print(f"\n(tool calls: {result.tool_call_count}, "
      f"hit ceiling: {result.stopped_at_ceiling})")