"""Summarise the JMeter HTML-dashboard statistics for the Assistant chat sampler.

    python3 reports/lab2/jmeter/jmeter_summary.py reports/lab2/jmeter/assistant [target]

p50 = median; p95 / p99 come from JMeter's own percentiles (statistics.json:
pct2ResTime = 95th, pct3ResTime = 99th with the default jmeter.properties).
"""
import json
import sys
from pathlib import Path

out = Path(sys.argv[1])
target = sys.argv[2] if len(sys.argv) > 2 else "?"
rows = []
for u in (5, 10, 20, 50):
    f = out / f"u{u}" / "statistics.json"
    if not f.exists():
        continue
    s = json.loads(f.read_text())["Assistant chat"]
    rows.append((u, s["sampleCount"], s["errorPct"], s["meanResTime"] / 1000, s["medianResTime"] / 1000,
                 s["pct2ResTime"] / 1000, s["pct3ResTime"] / 1000, s["throughput"] * 60))

lines = [f"Pair 11 | Lab 2 Part 5 | JMeter assistant load test (POST /assistant/chat) against {target}",
         "users start together (Synchronizing Timer), 1 request each; error = non-2xx, timeout, or empty answer", "",
         f"{'users':>5}{'reqs':>6}{'err%':>7}{'avg s':>8}{'p50 s':>8}{'p95 s':>8}{'p99 s':>8}{'req/min':>9}"]
for u, n, e, avg, p50, p95, p99, tpm in rows:
    lines.append(f"{u:>5}{n:>6}{e:>7.1f}{avg:>8.1f}{p50:>8.1f}{p95:>8.1f}{p99:>8.1f}{tpm:>9.2f}")
text = "\n".join(lines) + "\n"
(out / "assistant_summary.txt").write_text(text)
print("\n" + text + f"(saved {out / 'assistant_summary.txt'})")
