"""Recompute the reliability table from the saved run log.

The per-turn facts the table needs (tool calls and their arguments, failure
classes, repairs) are already in reports/lab1/partc/reliability_run.log. When
only the *counting* is wrong, re-running 24 turns through a local 4B model for
90 minutes to fix arithmetic is waste. This reads the log instead.

Pure standard library on purpose: it must run without the project's
dependencies, so a corrected table can be produced from the artefacts alone.

    python scripts/retally_reliability.py
"""
import ast
import json
import re
from collections import Counter
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[1] / "reports/lab1/partc"
EVAL = Path(__file__).resolve().parent / "eval_reliability.py"

CLASS_LABELS = [
    ("malformed_arguments", "Malformed arguments"),
    ("unknown_tool", "Unknown tool name"),
    ("text_instead_of_call", "Text where a call was required"),
    ("chain_lost", "Chain lost after two or more steps"),
    ("model_call_failed", "Model call failed (timeout)"),
]


def expects_tool_by_case() -> dict[str, bool]:
    """Read the expects_tool flag straight out of the CASES table."""
    block = re.search(r"^CASES.*?^\]", EVAL.read_text(), re.S | re.M)
    if not block:
        raise SystemExit("could not find the CASES block in eval_reliability.py")
    flags = dict(
        re.findall(r'\(\s*"([a-z_]+)"[^()]*?(True|False)\s*\)', block.group(0), re.S)
    )
    return {case: value == "True" for case, value in flags.items()}


def describe(cls: str, calls: list[str], assistant: str) -> str:
    """Reconstruct a readable example from what the log recorded."""
    if cls == "text_instead_of_call":
        return assistant[:140]
    if cls == "chain_lost":
        if len(calls) >= 6:
            return "hit the iteration ceiling"
        repeated = [c for c in set(calls) if calls.count(c) > 1]
        if repeated:
            return f"repeated an identical call: {repeated[0][:110]}"
    return "; ".join(calls)[:140] or "(no call recorded)"


def parse(text: str, flags: dict[str, bool]) -> dict | None:
    """Tally one pass. `text` is that pass's slice of the run log."""
    turns = [t for t in text.split("=" * 68) if "FAILURES:" in t]
    if not turns:
        return None

    counts: Counter[str] = Counter()
    unresolved: Counter[str] = Counter()
    examples: dict[str, str] = {}
    records = []
    valid = total_calls = repairs = 0

    for chunk in turns:
        header = re.search(r"\[(\d+)\]\s+(\S+)", chunk)
        tools = re.search(r"^TOOLS: (.+)$", chunk, re.M)
        failures = re.search(r"^FAILURES: (.+)$", chunk, re.M)
        repair = re.search(r"^REPAIRS: (\d+)(?: \(resolved=(\w+)\))?", chunk, re.M)
        if not (header and tools and failures):
            continue

        case = header.group(2)
        calls = re.findall(r"^\[tool call \d+\] (.+)$", chunk, re.M)
        assistant = (re.search(r"^ASSISTANT: (.*)$", chunk, re.M) or
                     re.match("", "")).group(1) if re.search(
                         r"^ASSISTANT: ", chunk, re.M) else ""
        # TOOLS is authoritative for the count; the [tool call] lines carry
        # the arguments and are only used for the example text.
        call_count = len(ast.literal_eval(tools.group(1).strip()))
        classes = (
            [] if failures.group(1).strip() == "none"
            else ast.literal_eval(failures.group(1).strip())
        )
        used = int(repair.group(1)) if repair else 0
        resolved = bool(repair and repair.group(2) == "True")
        wants_tool = flags.get(case, True)

        total_calls += call_count
        repairs += used
        for cls in classes:
            counts[cls] += 1
            if not resolved:
                unresolved[cls] += 1
            examples.setdefault(
                cls, f"[{case}] {describe(cls, calls, assistant)}")
        if not classes and (call_count or not wants_tool):
            valid += 1

        records.append({
            "turn": int(header.group(1)), "case": case,
            "expects_tool": wants_tool, "calls": call_count,
            "failures": classes, "repairs": used, "repair_resolved": resolved,
        })

    return {
        "turns": len(records), "valid_turns": valid,
        "total_calls": total_calls, "repairs": repairs,
        "counts": dict(counts), "unresolved": dict(unresolved),
        "examples": examples, "records": records,
    }


def passes() -> dict[str, str]:
    """Split the run log into its `before` and `after` halves."""
    log = OUT_DIR / "reliability_run.log"
    if not log.exists():
        raise SystemExit(f"{log} not found - run eval_reliability.py first")
    text = log.read_text(encoding="utf-8", errors="replace")
    marks = list(re.finditer(r"^# Reliability pass: (\w+)", text, re.M))
    if not marks:
        raise SystemExit("no pass header found in the run log")
    out = {}
    for i, m in enumerate(marks):
        stop = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        out[m.group(1)] = text[m.start():stop]
    return out


def main() -> None:
    flags = expects_tool_by_case()
    slices = passes()
    before = parse(slices.get("before", ""), flags) if "before" in slices else None
    after = parse(slices.get("after", ""), flags) if "after" in slices else None

    lines = [
        "# Tool-call reliability",
        "",
        "Recomputed from reliability_run.log by "
        "`scripts/retally_reliability.py`. Both passes run the same 24 "
        "assistant turns; the only difference is `run_assistant(repair=...)`.",
        "",
        "A turn counts as correct when it carries no failure of any class and "
        "it did the right *kind* of thing: it called a tool where a tool "
        "covers the request, or answered in prose where none does (four of "
        "the 24 turns are of that second kind).",
        "",
        "| Failure mode | Before repair | After repair | Still unresolved "
        "after repair | Example |",
        "| --- | --- | --- | --- | --- |",
    ]
    for key, label in CLASS_LABELS:
        b = "-" if before is None else str(before["counts"].get(key, 0))
        a = "-" if after is None else str(after["counts"].get(key, 0))
        still = "-" if after is None else str(after["unresolved"].get(key, 0))
        example = ""
        for stats in (after, before):
            if stats and key in stats["examples"]:
                example = stats["examples"][key]
                break
        lines.append(f"| {label} | {b} | {a} | {still} | {example} |")

    for name, stats in (("Before repair", before), ("After repair", after)):
        if not stats:
            continue
        lines += [
            "",
            f"**{name}**: {stats['turns']} turns, {stats['total_calls']} tool "
            f"calls, {stats['valid_turns']} turns correct, "
            f"{stats['repairs']} repair attempts.",
        ]

    (OUT_DIR / "reliability_table.md").write_text("\n".join(lines) + "\n",
                                                  encoding="utf-8")
    (OUT_DIR / "reliability_raw.json").write_text(
        json.dumps({"before": before, "after": after}, indent=2), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
