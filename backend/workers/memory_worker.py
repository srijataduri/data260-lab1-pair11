"""p11-memory-worker: memory.consolidate (Lab 2, Part 3).

Runs in the background, so /memory consolidate returns immediately and no
user request waits for the model.

Consolidation in three steps:
  (a) CODE   exact / near-identical text in the same category -> keep the newest
  (b) CODE   candidate pairs: for each entry, the 3 most similar entries in the
             same category by word overlap (~90 pairs for the 62-entry seed)
      MODEL  labels ONE pair at a time: SAME / CONTRADICT / DIFFERENT
  (c) CODE   decides: SAME -> keep the newest; CONTRADICT -> the newer date
             wins. The model never sees ids and can never write memory text.

v3: a CONTRADICT is only applied after a second YES/NO question confirms that
the later note replaces the earlier one (v2 had 5 false contradictions, which
deleted unrelated facts, e.g. "Has no Java experience" vs a Kafka note).

Version 1 asked the model to list all duplicate groups of a category as JSON.
qwen2.5:3b broke the JSON, used ids from another category and merged unrelated
facts (62 -> 47, 1 of 3 contradictions). A one-word answer per pair is a task
a 3B model can do.

Every decision is stored in consolidation_runs, so the report can show why
each entry was removed (and where the model was wrong).

Run:  OLLAMA_MODEL=qwen2.5:3b python -m backend.workers.memory_worker
"""

import difflib
import re
from datetime import datetime, timezone

from backend.app.assistant.memory import format_line
from backend.app.assistant.model_client import OllamaClient
from backend.app.mongo import get_mongo
from backend.workers.base import PoisonMessage, log, run_worker

WORKER = "p11-memory-worker"
NEAR_IDENTICAL = 0.90   # step (a) threshold. 0.85 wrongly merged two different searches (H2/H12 in the seed)

PROMPT = """Two notes about the same student, both in the category "{category}":

A ({date_a}): {text_a}
B ({date_b}): {text_b}

Answer with exactly one word:
SAME        - A and B state the same fact (different wording is fine)
CONTRADICT  - A and B are about the SAME topic and the later note reverses or
              changes the earlier one (example: "Dislikes startups" and later
              "Now wants to join a startup")
DIFFERENT   - they are about different topics, even if both mention a place,
              a class or a skill"""

# v3: a CONTRADICT deletes a fact, so it must be confirmed by a second, narrower
# question with the older note first. v2 deleted 5 unrelated facts this way.
CONFIRM_PROMPT = """Earlier note ({date_old}): {text_old}
Later note  ({date_new}): {text_new}

Does the later note change or reverse the SAME thing the earlier note says,
so that the earlier note is no longer true? Answer YES or NO."""

LABELS = ("CONTRADICT", "DIFFERENT", "SAME")
CANDIDATES_PER_ENTRY = 3
STOPWORDS = set("""a an the to of in for and or on at as is be by with from now no not only has have
had its this that then there are was were will can cannot does do my me i it so than more least about
after before again""".split())


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


def _newest(entries: list[dict]) -> dict:
    return max(entries, key=lambda e: (e["date"], e["id"]))


def _stems(text: str) -> set[str]:
    """Content words cut to 5 letters, so graduate / graduation match."""
    return {w[:5] for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS}


def candidate_pairs(entries: list[dict]) -> list[tuple[dict, dict]]:
    """For each entry, its CANDIDATES_PER_ENTRY most similar entries (Jaccard on stems)."""
    pairs: dict[tuple[int, int], tuple[dict, dict]] = {}
    for a in entries:
        scored = []
        for b in entries:
            if a is b:
                continue
            sa, sb = _stems(a["description"]), _stems(b["description"])
            overlap = len(sa & sb) / len(sa | sb) if sa | sb else 0.0
            if overlap > 0:
                scored.append((overlap, b))
        scored.sort(key=lambda x: -x[0])
        for _, b in scored[:CANDIDATES_PER_ENTRY]:
            key = tuple(sorted((a["id"], b["id"])))
            pairs.setdefault(key, (a, b) if a["id"] < b["id"] else (b, a))
    return list(pairs.values())


def _label(text: str) -> str | None:
    words = re.findall(r"[A-Z]+", text.upper())
    return next((w for w in words if w in LABELS), None)


class Plan:
    """Collects removals; an id is removed at most once, with its reason."""

    def __init__(self, by_id: dict[int, dict]):
        self.by_id = by_id
        self.removed: dict[int, dict] = {}

    def remove(self, loser: dict, winner: dict, reason: str) -> None:
        if loser["id"] in self.removed or loser["id"] == winner["id"]:
            return
        self.removed[loser["id"]] = {
            "removed_id": loser["id"], "removed_line": format_line(loser),
            "kept_id": winner["id"], "kept_line": format_line(winner), "reason": reason,
        }

    def alive(self, entries: list[dict]) -> list[dict]:
        return [e for e in entries if e["id"] not in self.removed]


def step_a_near_identical(entries: list[dict], plan: Plan) -> None:
    for i, a in enumerate(entries):
        for b in entries[i + 1:]:
            if a["category"] != b["category"]:
                continue
            ratio = difflib.SequenceMatcher(None, _norm(a["description"]), _norm(b["description"])).ratio()
            if ratio >= NEAR_IDENTICAL:
                keep = _newest([a, b])
                plan.remove(b if keep is a else a, keep, f"near-identical text (code, ratio {ratio:.2f})")


def step_b_c_pairs(category: str, entries: list[dict], plan: Plan, client: OllamaClient,
                   notes: list[dict]) -> None:
    for a, b in candidate_pairs(plan.alive(entries)):
        if a["id"] in plan.removed or b["id"] in plan.removed:
            continue                                   # already decided earlier in this run
        prompt = PROMPT.format(category=category, date_a=a["date"], text_a=a["description"],
                               date_b=b["date"], text_b=b["description"])
        raw = client.complete([{"role": "user", "content": prompt}]).content
        label = _label(raw)
        notes.append({"category": category, "a": a["id"], "b": b["id"], "label": label,
                      "model_output": raw.strip()[:80]})
        if label is None:
            continue                                   # unreadable answer -> change nothing
        keep = _newest([a, b])
        older = a if keep is b else b
        if label == "SAME":
            plan.remove(older, keep, "duplicate meaning (model said SAME, code kept newest)")
        elif label == "CONTRADICT":
            confirm_raw = client.complete([{"role": "user", "content": CONFIRM_PROMPT.format(
                date_old=older["date"], text_old=older["description"],
                date_new=keep["date"], text_new=keep["description"])}]).content
            confirmed = "YES" in re.findall(r"[A-Z]+", confirm_raw.upper())[:3]
            notes[-1]["confirm"] = "YES" if confirmed else "NO"
            if confirmed:
                plan.remove(older, keep, "contradiction (model said CONTRADICT + confirmed, newer date wins)")


def handle(envelope: dict) -> str:
    try:
        student_id = int(envelope["payload"]["student_id"])
    except (KeyError, TypeError, ValueError) as exc:
        raise PoisonMessage(f"bad payload: {exc}")

    db = get_mongo()
    started = datetime.now(timezone.utc)
    entries = list(db.student_memory.find({"student_id": student_id}, {"_id": 0}).sort([("date", 1), ("id", 1)]))
    if not entries:
        return f"student {student_id} has no memory; nothing to do"

    plan = Plan({e["id"]: e for e in entries})
    notes: list[dict] = []

    step_a_near_identical(entries, plan)

    client = OllamaClient(timeout=180)          # a hung model call -> retried by base.py, then DLQ
    for category in sorted({e["category"] for e in entries}):
        group = [e for e in entries if e["category"] == category]
        n_pairs = len(candidate_pairs(plan.alive(group)))
        log(WORKER, f"student {student_id}: '{category}' - asking model about {n_pairs} candidate pairs")
        step_b_c_pairs(category, group, plan, client, notes)

    removed_ids = list(plan.removed)
    db.student_memory.delete_many({"student_id": student_id, "id": {"$in": removed_ids}})
    after = db.student_memory.count_documents({"student_id": student_id})

    db.consolidation_runs.insert_one({
        "student_id": student_id, "event_id": envelope["event_id"], "trace_id": envelope["trace_id"],
        "model": client.model, "started_at": started, "finished_at": datetime.now(timezone.utc),
        "entries_before": len(entries), "entries_after": after,
        "decisions": list(plan.removed.values()), "model_notes": notes,
    })
    return f"student {student_id}: {len(entries)} -> {after} entries ({len(removed_ids)} removed)"


if __name__ == "__main__":
    run_worker(WORKER, ["memory.consolidate"], handle)
