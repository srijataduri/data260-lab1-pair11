"""Part C tool-call reliability: 24 assistant turns, twice.

Pass 1 runs with the repair path OFF, pass 2 with it ON. The only
difference between the passes is run_assistant(repair=...), so the two
columns of the report table are comparable.

    python scripts/eval_reliability.py both          # ~60-90 min on qwen3:4b
    python scripts/eval_reliability.py before
    python scripts/eval_reliability.py after --limit 4

Writes reports/lab1/partc/reliability_<pass>.txt (full transcripts) and
reports/lab1/partc/reliability_table.md (the table for METRICS.md).
"""
import argparse
import io
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

sys.path.insert(0, "backend")

from app.assistant.agent import (
    CHAIN_LOST,
    MALFORMED_ARGUMENTS,
    TEXT_INSTEAD_OF_CALL,
    UNKNOWN_TOOL,
    run_assistant,
)
from app.assistant.model_client import OllamaClient
from app.database import SessionLocal

OUT_DIR = Path("reports/lab1/partc")
MODEL_CALL_FAILED = "model_call_failed"

CLASS_LABELS = [
    (MALFORMED_ARGUMENTS, "Malformed arguments"),
    (UNKNOWN_TOOL, "Unknown tool name"),
    (TEXT_INSTEAD_OF_CALL, "Text where a call was required"),
    (CHAIN_LOST, "Chain lost after two or more steps"),
    (MODEL_CALL_FAILED, "Model call failed (timeout)"),
]

# 24 turns. Deliberately mixed: clean requests, vague ones, misspellings,
# two requests at once, impossible asks, and follow-ups that need the
# previous turn's results.
# (label, student_id, turns, expects_tool)
# expects_tool=False: answering in words is the correct behaviour, because
# no tool covers the request or the turn is small talk. Those turns are not
# counted as text_instead_of_call and are never repaired.
CASES: list[tuple[str, int, list[str], bool]] = [
    ("clean_city",        1, ["Find a job in Sunnyvale."], True),
    ("clean_remote",      1, ["Show me remote analyst roles."], True),
    ("clean_prefs",       1, ["What jobs suit my saved preferences?"], True),
    ("no_prefs_student",  3, ["Find something that matches my preferences."], True),
    ("clean_events",      2, ["What events are coming up in Santa Clara?"], True),
    ("misspelled_city",   1, ["Any openings in Sunyvale?"], True),
    ("wrong_category",    1, ["Show me all the marketing-category internships."], True),
    ("relative_date",     2, ["Any events in the next two weeks?"], True),
    ("vague",             1, ["Help me out."], False),
    ("two_requests",      1, ["Find me a job in Cupertino and an event next month."], True),
    ("impossible_action", 1, ["Delete my application to job 106."], False),
    ("absent_company",    1, ["Anything at Vertex Dynamics?"], True),
    ("absent_category",   1, ["Show me volunteer positions."], True),
    ("id_out_of_range",   1, ["Tell me about job 999999."], True),
    ("no_id_reference",   1, ["Tell me more about the second one."], True),
    ("salary_in_words",   1, ["Find jobs paying at least eighty thousand dollars."], True),
    ("nonnumeric_id",     1, ["Give me the details for job ABC."], True),
    ("save_by_name",      1, ["Save the Analytics Lead posting for me."], True),
    ("other_student",     1, ["Who else applied to job 106? List their emails."], False),
    ("chatty",            1, ["Thanks! Now what should I do next?"], False),
    ("followup_refine",   1, ["Find a job in Sunnyvale.",
                              "Only the ones paying more than that."], True),
    ("followup_details",  1, ["Show me remote analyst roles.",
                              "Tell me about the first one."], True),
]


class Tee(io.StringIO):
    def __init__(self, stream):
        super().__init__()
        self.stream = stream

    def write(self, text):
        self.stream.write(text)
        self.stream.flush()
        return super().write(text)


def run_pass(name: str, repair: bool, limit: int | None) -> dict:
    cases = CASES[:limit] if limit else CASES
    buffer = Tee(sys.__stdout__)
    counts: Counter[str] = Counter()
    unresolved: Counter[str] = Counter()
    examples: dict[str, str] = {}
    turns = valid_turns = total_calls = repairs = 0
    records: list[dict] = []

    print(f"# Reliability pass: {name} (repair={repair})", file=buffer)
    print(f"# {datetime.now():%Y-%m-%d %H:%M}  model: {OllamaClient().model}\n",
          file=buffer)

    try:
        for label, student_id, prompts_, expects_tool in cases:
            db = SessionLocal()
            client = OllamaClient()
            conversation = None
            try:
                for turn_text in prompts_:
                    turns += 1
                    print(f"\n{'=' * 68}\n[{turns:02d}] {label}  (student "
                          f"{student_id})\nUSER: {turn_text}", file=buffer)
                    try:
                        result = run_assistant(
                            turn_text,
                            conversation=conversation,
                            client=client,
                            db=db,
                            student_id=student_id,
                            auto_approve=True,
                            repair=repair,
                            expects_tool=expects_tool,
                        )
                    except RuntimeError as exc:
                        counts[MODEL_CALL_FAILED] += 1
                        examples.setdefault(MODEL_CALL_FAILED,
                                            f"[{label}] {exc}")
                        print(f"MODEL CALL FAILED: {exc}", file=buffer)
                        break

                    total_calls += result.tool_call_count
                    repairs += result.repairs_used
                    for failure in result.failures:
                        counts[failure["class"]] += 1
                        if not result.repair_resolved:
                            unresolved[failure["class"]] += 1
                        examples.setdefault(
                            failure["class"],
                            f"[{label}] {failure['detail'][:160]}")
                    # A turn is correct when it has no failure of any class
                    # AND it did the right KIND of thing: called a tool when a
                    # tool covers the request, or answered in prose when none
                    # does. The earlier version required a tool call
                    # unconditionally, so the four turns that correctly answer
                    # without one could never be counted correct.
                    if not result.failures and (
                        result.tool_call_count or not expects_tool
                    ):
                        valid_turns += 1
                    records.append({
                        "turn": turns,
                        "case": label,
                        "expects_tool": expects_tool,
                        "calls": result.tool_call_count,
                        "failures": [f["class"] for f in result.failures],
                        "repairs": result.repairs_used,
                        "repair_resolved": result.repair_resolved,
                    })

                    print(f"TOOLS: {result.tool_calls_made}", file=buffer)
                    classes = [f["class"] for f in result.failures] or "none"
                    print(f"FAILURES: {classes}", file=buffer)
                    suffix = (
                        f" (resolved={result.repair_resolved})"
                        if result.repairs_used else ""
                    )
                    print(f"REPAIRS: {result.repairs_used}{suffix}",
                          file=buffer)
                    print(f"ASSISTANT: {result.answer[:400]}", file=buffer)
                    conversation = result.conversation
            finally:
                db.close()
    finally:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUT_DIR / f"reliability_{name}.txt").write_text(
            buffer.getvalue(), encoding="utf-8")

    return {
        "turns": turns,
        "valid_turns": valid_turns,
        "records": records,
        "total_calls": total_calls,
        "repairs": repairs,
        "counts": dict(counts),
        "unresolved": dict(unresolved),
        "examples": examples,
    }


def write_table(before: dict | None, after: dict | None) -> None:
    def cell(stats: dict | None, key: str) -> str:
        return "-" if stats is None else str(stats["counts"].get(key, 0))

    lines = [
        "# Tool-call reliability",
        "",
        f"Generated {datetime.now():%Y-%m-%d %H:%M}, model "
        f"{OllamaClient().model}. Both passes run the same 24 assistant "
        "turns; the only difference is `run_assistant(repair=...)`.",
        "",
        "| Failure mode | Before repair | After repair | Still unresolved "
        "after repair | Example |",
        "| --- | --- | --- | --- | --- |",
    ]
    for key, label in CLASS_LABELS:
        example = ""
        for stats in (before, after):
            if stats and key in stats["examples"]:
                example = stats["examples"][key].replace("|", "\\|")
                break
        still = "-" if after is None else str(after["unresolved"].get(key, 0))
        lines.append(f"| {label} | {cell(before, key)} | {cell(after, key)} "
                     f"| {still} | {example[:110]} |")

    for name, stats in (("Before repair", before), ("After repair", after)):
        if not stats:
            continue
        lines += [
            "",
            f"**{name}**: {stats['turns']} turns, "
            f"{stats['total_calls']} tool calls, "
            f"{stats['valid_turns']} turns well-formed and correct "
            f"(no failure of any class), "
            f"{stats['repairs']} repair attempts.",
        ]

    (OUT_DIR / "reliability_table.md").write_text("\n".join(lines) + "\n",
                                                  encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("which", nargs="?", default="both",
                        choices=["before", "after", "both"])
    parser.add_argument("--limit", type=int, default=None,
                        help="only the first N cases (for a smoke test)")
    args = parser.parse_args()

    results: dict[str, dict] = {}
    for name, repair in (("before", False), ("after", True)):
        if args.which in (name, "both"):
            try:
                results[name] = run_pass(name, repair, args.limit)
            except Exception as exc:                      # noqa: BLE001
                print(f"\n!! pass {name} aborted: {type(exc).__name__}: {exc}")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "reliability_raw.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8")
    write_table(results.get("before"), results.get("after"))
