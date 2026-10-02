"""Run the five required Lab 1 Part B test queries and save each transcript.

    python scripts/run_transcripts.py            # all five
    python scripts/run_transcripts.py 3 4        # only cases 3 and 4

Each case writes reports/lab1/transcripts/0N_<slug>.txt containing every
tool call, the tool-call count, and the final answer.
"""
import argparse
import io
import sys
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

sys.path.insert(0, "backend")

from app.assistant.agent import run_assistant
from app.assistant.model_client import OllamaClient
from app.database import SessionLocal

OUT_DIR = Path("reports/lab1/transcripts")

# (slug, student_id, [turn, turn, ...])
CASES = [
    ("internship_in_my_city", 1, ["Find an internship in my city."]),
    ("remote_data_science", 1, ["Find a remote data science internship."]),
    ("cs_event_next_month", 2, ["Find an event for computer science students next month."]),
    ("followup_refine", 1, [
        "Find an internship in my city.",
        "Make it closer or higher paying.",
    ]),
    ("absent_company", 1, ["Do you have any openings at Vertex Dynamics?"]),
]


def run_case(number: int, slug: str, student_id: int, turns: list[str]) -> None:
    client = OllamaClient()
    db = SessionLocal()
    buffer = io.StringIO()
    conversation = None
    started = datetime.now()

    try:
        with redirect_stdout(buffer):
            print(f"# Case {number}: {slug}")
            print(f"# student_id={student_id}  model={client.model}  "
                  f"started={started:%Y-%m-%d %H:%M:%S}")
            for index, turn in enumerate(turns, start=1):
                print(f"\n## Turn {index}")
                print(f"USER: {turn}")
                result = run_assistant(
                    turn,
                    conversation=conversation,
                    client=client,
                    db=db,
                    student_id=student_id,
                    auto_approve=True,
                )
                print(f"ASSISTANT: {result.answer}")
                print(f"(tool calls this turn: {result.tool_call_count}; "
                      f"hit ceiling: {result.stopped_at_ceiling})")
                conversation = result.conversation
    finally:
        db.close()

    text = buffer.getvalue()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / f"{number:02d}_{slug}.txt"
    path.write_text(text, encoding="utf-8")
    print(text)
    elapsed = (datetime.now() - started).total_seconds()
    print(f"--> saved {path} ({elapsed:.0f}s)\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cases", nargs="*", type=int,
                        help="case numbers 1-5; default all")
    wanted = parser.parse_args().cases or list(range(1, len(CASES) + 1))
    for number in wanted:
        slug, student_id, turns = CASES[number - 1]
        run_case(number, slug, student_id, turns)