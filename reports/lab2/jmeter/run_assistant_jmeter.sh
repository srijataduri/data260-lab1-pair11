#!/bin/bash
# Lab 2 Part 5: assistant chat at 5/10/20/50 users with JMeter (non-GUI).
# Usage (repo root):  bash reports/lab2/jmeter/run_assistant_jmeter.sh
# On EKS:             HOST=<frontend ELB host> PORT=80 bash reports/lab2/jmeter/run_assistant_jmeter.sh
set -e
HOST=${HOST:-127.0.0.1}
PORT=${PORT:-9110}
DIR=reports/lab2/jmeter
OUT=$DIR/assistant
mkdir -p "$OUT"
for u in 5 10 20 50; do
  rm -rf "$OUT/u$u" "$OUT/u$u.jtl"
  echo "=== $u users against $HOST:$PORT ==="
  jmeter -n -t "$DIR/assistant-load-test.jmx" -Jusers=$u -Jhost="$HOST" -Jport="$PORT" \
         -l "$OUT/u$u.jtl" -e -o "$OUT/u$u"
  sleep 5
done
python3 "$DIR/jmeter_summary.py" "$OUT" "$HOST:$PORT"
