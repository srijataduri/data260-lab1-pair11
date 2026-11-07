"""Compare the latest consolidation with the seed answer key (Lab 2, Part 3).

Run from the repo root after the memory worker has finished:
    python -m backend.memory_report          # student 1, latest run
    python -m backend.memory_report 1 1      # student 1, first run (writes memory_eval_run1.txt)

Writes reports/lab2/memory/memory_after.txt and memory_eval.txt.
"""

import json
import sys
from collections import Counter
from pathlib import Path

from .app.assistant.memory import format_line
from .app.mongo import get_mongo

OUT_DIR = Path("reports/lab2/memory")


def main(student_id: int, run_number: int | None = None) -> None:
    db = get_mongo()
    runs = list(db.consolidation_runs.find({"student_id": student_id}).sort("finished_at", 1))
    if not runs:
        sys.exit("no consolidation run found - run /memory consolidate first")
    run = runs[run_number - 1] if run_number else runs[-1]
    suffix = f"_run{run_number}" if run_number else ""
    key = {k["id"]: k for k in json.loads((OUT_DIR / "seed_key.json").read_text())}
    removed = {d["removed_id"]: d for d in run["decisions"]}
    remaining = list(db.student_memory.find({"student_id": student_id}, {"_id": 0}).sort([("date", 1), ("id", 1)]))

    # ---- memory_after.txt
    after = [f"Xu Wang | DATA 260 Lab 2 | memory AFTER consolidation (student {student_id})",
             f"model: {run['model']}   entries: {run['entries_before']} -> {run['entries_after']}",
             ""] + [f"{e['id']:>3}. {format_line(e)}" for e in remaining]
    if not run_number:      # memory_after.txt only describes the CURRENT memory
        (OUT_DIR / "memory_after.txt").write_text("\n".join(after) + "\n")

    # ---- evaluation against the answer key, by GROUP.
    # A group = one fact + its exact/near duplicates. The worker keeps the
    # NEWEST copy, so which member survives does not matter; the group is
    # correct when exactly one member is left.
    by_key = {k["key"]: i for i, k in key.items()}
    group_of = {}
    for i, k in key.items():
        if k["kind"] in {"exact_dup", "near_dup"}:
            group_of[i] = by_key[k["refers_to"]]
        else:
            group_of[i] = i
    groups: dict[int, list[int]] = {}
    for i, g in group_of.items():
        groups.setdefault(g, []).append(i)

    tally = Counter()
    missed, wrong = [], []
    for g, members in groups.items():
        if key[g]["kind"] in {"contra_old", "contra_new"}:
            continue
        left = [m for m in members if m not in removed]
        if len(members) == 1:
            tally["single facts kept" if left else "single facts WRONGLY REMOVED"] += 1
            if not left:
                d = removed[g]
                wrong.append(f"  WRONG   #{g:<3} {key[g]['line']}\n"
                             f"          removed because: {d['reason']} -> kept #{d['kept_id']} {d['kept_line']}")
        elif len(left) == 1:
            tally["duplicate groups merged to 1"] += 1
        elif len(left) == 0:
            tally["duplicate groups LOST (0 left)"] += 1
            wrong.append(f"  LOST    group of #{g}: {key[g]['line']} - every copy removed")
        else:
            tally["duplicate groups NOT fully merged"] += 1
            missed.append(f"  MISSED  {len(left)} copies left of: {key[g]['line']}  ids {left}")

    # merges across different facts (outcome may look fine, the reason is wrong)
    for d in run["decisions"]:
        a, b = d["removed_id"], d["kept_id"]
        same_group = group_of.get(a) == group_of.get(b)
        contra_pair = {key[a]["kind"], key[b]["kind"]} == {"contra_old", "contra_new"} and \
            key[a]["refers_to"] == key[b]["key"]
        if not same_group and not contra_pair:
            tally["merges between DIFFERENT facts"] += 1
            wrong.append(f"  BAD MERGE #{a} '{key[a]['line']}'\n"
                         f"            treated as {d['reason'].split(' (')[0]} of #{b} '{key[b]['line']}'")

    # contradictions: did the newer side win?
    contra = []
    for i, k in key.items():
        if k["kind"] == "contra_old":
            new_id = by_key[k["refers_to"]]
            ok = i in removed and new_id not in removed
            reason = removed[i]["reason"].split(" (")[0] if i in removed else "-"
            tally["contradictions resolved" if ok else "contradictions NOT resolved"] += 1
            contra.append(f"  {'OK  ' if ok else 'FAIL'} old #{i} removed={i in removed} ({reason}), "
                          f"new #{new_id} kept={new_id not in removed}")

    lines = [
        f"Xu Wang | DATA 260 Lab 2 | consolidation vs. answer key (student {student_id}, "
        f"run {run_number or len(runs)} of {len(runs)}, {run['finished_at']:%Y-%m-%d %H:%M} UTC)",
        f"model {run['model']} | {run['entries_before']} -> {run['entries_after']} entries "
        f"| target < 40: {'PASS' if run['entries_after'] < 40 else 'FAIL'}",
        "",
        "by kind:",
        *[f"  {k:<28} {v}" for k, v in sorted(tally.items())],
        "",
        "contradictions (newer must win):",
        *contra,
        "",
        f"errors ({len(wrong)}):", *(wrong or ["  none"]),
        "",
        f"not merged ({len(missed)}):", *(missed or ["  none"]),
        "",
        "removal reasons:",
        *[f"  {r:<55} {n}" for r, n in Counter(d["reason"].split(" (ratio")[0] for d in run["decisions"]).items()],
        "",
        "model answers per candidate pair (v2 worker):",
        *([f"  [{n['category']:<10}] #{n['a']:<3} vs #{n['b']:<3} -> {n['label'] or 'UNREADABLE: ' + n['model_output']}"
           + (f"  (confirm: {n['confirm']})" if n.get("confirm") else "")
           for n in run["model_notes"] if "a" in n]
          or [f"  [{n['category']}] {n['model_output'].strip()[:300]}" for n in run["model_notes"]]),
    ]
    (OUT_DIR / f"memory_eval{suffix}.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\n(saved {OUT_DIR / f'memory_eval{suffix}.txt'})")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 1,
         int(sys.argv[2]) if len(sys.argv) > 2 else None)
