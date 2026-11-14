"""Tracing evidence (Lab 2, Part 6). Needs uvicorn on :9110 and Ollama.

    python -m backend.trace_analysis latency [N] [CONCURRENCY]   # default 50 requests, 1 at a time
    python -m backend.trace_analysis failed     # run with Ollama STOPPED -> one failed trace
    python -m backend.trace_analysis kafka      # /memory consolidate -> trace through Kafka + worker
    python -m backend.trace_analysis load [5,10,20,50] [ROUNDS]   # concurrent users, p50/p95/p99, errors

Writes reports/lab2/tracing/: latency_50.txt, trace_success.json, trace_failed.json, trace_kafka.json,
load_test.txt, load_test.csv
"""

import csv
import json
import threading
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


def pct(values: list[float], p: float) -> float:
    """Nearest-rank percentile (with few samples, p99 is the slowest request)."""
    ordered = sorted(values)
    rank = max(1, -(-len(ordered) * p // 100))
    return ordered[int(rank) - 1]


def student_login(client: httpx.Client, number: int) -> dict:
    r = client.post("/auth/student/login", json={"email": f"student{number:04d}@pair11.test",
                                                  "password": "StudentPass123"})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def load(levels: list[int], rounds: int) -> None:
    """N students start at the same moment (a barrier), each sends ROUNDS
    assistant requests in a new conversation. A request counts as an error if
    it raises (timeout, connection), returns non-200, or returns no answer."""
    client = httpx.Client(base_url=API, timeout=httpx.Timeout(1200, connect=10),
                          limits=httpx.Limits(max_connections=200, max_keepalive_connections=200))
    print(f"Xu Wang | DATA 260 Lab 2 | assistant load test, levels {levels}, {rounds} request(s) per user",
          flush=True)
    rows, detail = [], []
    for users in levels:
        headers = [student_login(client, i + 1) for i in range(users)]
        barrier = threading.Barrier(users)
        results: list[dict] = []
        lock = threading.Lock()

        def user(i: int) -> None:
            barrier.wait()
            for r in range(rounds):
                prompt = PROMPTS[(i + r) % len(PROMPTS)]
                t0 = time.perf_counter()
                rec = {"users": users, "user": i + 1, "prompt": prompt, "status": "exception",
                       "ms": 0.0, "trace_id": "", "error": ""}
                try:
                    resp = client.post("/assistant/chat", json={"message": prompt}, headers=headers[i])
                    rec["status"] = resp.status_code
                    rec["trace_id"] = resp.headers.get("x-trace-id", "")
                    if resp.status_code != 200:
                        rec["error"] = resp.text[:120]
                    elif not resp.json().get("answer", "").strip():
                        rec["error"] = "empty answer"
                except Exception as exc:                      # timeout, connection refused, ...
                    rec["error"] = type(exc).__name__
                rec["ms"] = (time.perf_counter() - t0) * 1000
                with lock:
                    results.append(rec)
                    print(f"  [{users:>2} users] {len(results):>3}/{users * rounds} "
                          f"{rec['status']} {rec['ms'] / 1000:6.1f}s {rec['error']}", flush=True)

        start = time.perf_counter()
        with ThreadPoolExecutor(max_workers=users) as pool:
            list(pool.map(user, range(users)))
        wall = time.perf_counter() - start

        time.sleep(1)
        lat = [r["ms"] for r in results]
        errors = [r for r in results if r["error"]]
        waits, infer = [], []
        for r in results:
            t = load_trace(r["trace_id"]) if r["trace_id"] else None
            if t:
                b = breakdown(t)
                waits.append(b["queue_wait"])
                infer.append(b["model_inference"])
        rows.append({
            "users": users, "requests": len(results), "errors": len(errors),
            "error_rate_%": round(100 * len(errors) / len(results), 1),
            "p50_s": round(pct(lat, 50) / 1000, 1), "p95_s": round(pct(lat, 95) / 1000, 1),
            "p99_s": round(pct(lat, 99) / 1000, 1), "max_s": round(max(lat) / 1000, 1),
            "mean_queue_wait_s": round(statistics.mean(waits) / 1000, 1) if waits else 0.0,
            "mean_inference_s": round(statistics.mean(infer) / 1000, 1) if infer else 0.0,
            "throughput_req_per_min": round(60 * len(results) / wall, 2),
        })
        detail += results
        print(f"  -> {rows[-1]}\n", flush=True)
        time.sleep(5)

    header = (f"{'users':>5}{'reqs':>6}{'err%':>7}{'p50 s':>8}{'p95 s':>8}{'p99 s':>8}"
              f"{'queue s':>9}{'model s':>9}{'req/min':>9}")
    lines = [f"Xu Wang | DATA 260 Lab 2 | assistant load test (POST /assistant/chat, model qwen2.5:3b "
             f"on the local Ollama, {rounds} request(s) per user, users start together)",
             "error = exception/timeout, non-200 status, or empty answer; "
             "percentiles are nearest-rank (p99 = slowest request when n < 100)",
             "queue s = mean wait on the assistant lock; model s = mean model inference per request",
             "", header]
    for r in rows:
        lines.append(f"{r['users']:>5}{r['requests']:>6}{r['error_rate_%']:>7.1f}{r['p50_s']:>8.1f}"
                     f"{r['p95_s']:>8.1f}{r['p99_s']:>8.1f}{r['mean_queue_wait_s']:>9.1f}"
                     f"{r['mean_inference_s']:>9.1f}{r['throughput_req_per_min']:>9.2f}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "load_test.txt").write_text("\n".join(lines) + "\n")
    with open(OUT / "load_test.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(detail[0].keys()))
        w.writeheader()
        w.writerows(detail)
    print("\n" + "\n".join(lines))
    print(f"\n(saved {OUT / 'load_test.txt'} and {OUT / 'load_test.csv'})")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "latency"
    if mode == "latency":
        latency(int(sys.argv[2]) if len(sys.argv) > 2 else 50, int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    elif mode == "failed":
        failed()
    elif mode == "kafka":
        kafka()
    elif mode == "load":
        levels = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else [5, 10, 20, 50]
        load(levels, int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    else:
        sys.exit(__doc__)
