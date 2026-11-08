"""Tracing evidence (Lab 2, Part 6). Needs uvicorn on :9110 and Ollama.

    python -m backend.trace_analysis latency [N] [CONCURRENCY]   # default 50 requests, 1 at a time
    python -m backend.trace_analysis failed     # run with Ollama STOPPED -> one failed trace
    python -m backend.trace_analysis kafka      # /memory consolidate -> trace through Kafka + worker

Writes reports/lab2/tracing/: latency_50.txt, trace_success.json, trace_failed.json, trace_kafka.json
"""

import json
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from .app.mongo import get_mongo

API = "http://localhost:9110"
OUT = Path("reports/lab2/tracing")
PROMPTS = [
    "Find internships in Sunnyvale",
    "Show me data science jobs",
    "Any career events next week?",
    "Find part time jobs in Santa Clara",
    "What internships pay at least 5000?",
    "Find jobs that need Python",
    "Show upcoming events in Cupertino",
    "Find remote jobs",
    "Search for software engineering internships",
    "What are my saved preferences?",
]
STAGES = ["queue_wait", "model_inference", "tool_execution", "db_query", "http_call"]


def login(client: httpx.Client) -> dict:
    token = client.post("/auth/student/login", json={"email": "student0001@pair11.test",
                                                      "password": "StudentPass123"}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def ask(client: httpx.Client, headers: dict, message: str) -> tuple[str, int, float]:
    t0 = time.perf_counter()
    r = client.post("/assistant/chat", json={"message": message}, headers=headers)
    return r.headers.get("x-trace-id", ""), r.status_code, (time.perf_counter() - t0) * 1000


def load_trace(trace_id: str) -> dict | None:
    return get_mongo().traces.find_one({"trace_id": trace_id}, {"_id": 0})


def breakdown(trace: dict) -> dict[str, float]:
    """ms per stage for one trace. DB queries made INSIDE a tool call are
    subtracted from tool_execution, so the stages do not count time twice."""
    spans = trace.get("spans", [])
    total = {s: 0.0 for s in STAGES}
    tools = [(sp["at_ms"], sp["at_ms"] + sp["ms"]) for sp in spans if sp["stage"] == "tool_execution"]
    for sp in spans:
        if sp["stage"] in total:
            total[sp["stage"]] += sp["ms"]
    db_in_tools = sum(sp["ms"] for sp in spans if sp["stage"] == "db_query"
                      and any(a <= sp.get("at_ms", -1) <= b for a, b in tools))
    total["tool_execution"] -= db_in_tools          # tool logic only
    accounted = sum(total.values())
    total["other (framework, serialization)"] = max(0.0, trace.get("total_ms", accounted) - accounted)
    return total


def latency(n: int, concurrency: int) -> None:
    client = httpx.Client(base_url=API, timeout=400)
    headers = login(client)
    print(f"Xu Wang | DATA 260 Lab 2 | {n} assistant requests, concurrency {concurrency}", flush=True)

    def one(i: int):
        trace_id, status, ms = ask(client, headers, PROMPTS[i % len(PROMPTS)])
        print(f"  {i + 1:>2}/{n} {status} {ms / 1000:6.1f}s trace={trace_id[:8]}", flush=True)
        return trace_id, status

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(one, range(n)))

    time.sleep(1)
    traces = [t for t in (load_trace(tid) for tid, _ in results if tid) if t]
    ok = [t for t in traces if t.get("status") == 200]
    per_stage = {k: [] for k in STAGES + ["other (framework, serialization)"]}
    for t in ok:
        for k, v in breakdown(t).items():
            per_stage[k].append(v)
    totals = [t["total_ms"] for t in ok]
    grand = sum(sum(v) for v in per_stage.values()) or 1

    lines = [f"Xu Wang | DATA 260 Lab 2 | latency by stage, {len(ok)} successful of {n} requests "
             f"(concurrency {concurrency}, model qwen2.5:3b)",
             f"end-to-end: mean {statistics.mean(totals) / 1000:.1f}s, "
             f"p50 {statistics.median(totals) / 1000:.1f}s, "
             f"p95 {sorted(totals)[int(0.95 * (len(totals) - 1))] / 1000:.1f}s",
             "", f"{'stage':<36}{'mean ms':>10}{'share':>8}"]
    ranked = sorted(per_stage.items(), key=lambda kv: -sum(kv[1]))
    for stage, values in ranked:
        lines.append(f"{stage:<36}{statistics.mean(values) if values else 0:>10.1f}"
                     f"{100 * sum(values) / grand:>7.1f}%")
    lines += ["", f"dominant stage: {ranked[0][0]}"]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "latency_50.txt").write_text("\n".join(lines) + "\n")
    if ok:
        (OUT / "trace_success.json").write_text(json.dumps(ok[0], indent=2, default=str))
    print("\n" + "\n".join(lines))
    print(f"\n(saved {OUT / 'latency_50.txt'} and {OUT / 'trace_success.json'})")


def failed() -> None:
    client = httpx.Client(base_url=API, timeout=200)
    trace_id, status, ms = ask(client, login(client), "Find internships in Sunnyvale")
    time.sleep(1)
    trace = load_trace(trace_id)
    print(f"status {status} after {ms / 1000:.1f}s, trace {trace_id}")
    print(json.dumps(trace, indent=2, default=str))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "trace_failed.json").write_text(json.dumps(trace, indent=2, default=str))
    print(f"\n(saved {OUT / 'trace_failed.json'})")


def kafka() -> None:
    client = httpx.Client(base_url=API, timeout=60)
    trace_id, status, ms = ask(client, login(client), "/memory consolidate")
    print(f"/memory consolidate -> {status} in {ms:.0f} ms, trace {trace_id}; waiting for the memory worker...")
    for _ in range(120):
        trace = load_trace(trace_id)
        if trace and any(sp["stage"] == "worker" for sp in trace.get("spans", [])):
            break
        time.sleep(2)
    print(json.dumps(trace, indent=2, default=str))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "trace_kafka.json").write_text(json.dumps(trace, indent=2, default=str))
    print(f"\n(saved {OUT / 'trace_kafka.json'})")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "latency"
    if mode == "latency":
        latency(int(sys.argv[2]) if len(sys.argv) > 2 else 50, int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    elif mode == "failed":
        failed()
    elif mode == "kafka":
        kafka()
    else:
        sys.exit(__doc__)
