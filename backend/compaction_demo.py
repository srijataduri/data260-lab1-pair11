"""Token tracking + compaction + recall, end to end through the real API (Lab 2, Part 6).

Needs uvicorn on :9110 and Ollama. Run from the repo root:
    python -m backend.compaction_demo
Saves the transcript to reports/lab2/context/compaction_demo.txt
"""

from pathlib import Path

import httpx

API = "http://localhost:9110"
OUT = Path("reports/lab2/context/compaction_demo.txt")
TURNS = [
    "Find internships in Sunnyvale",
    "Show me the details of the first one",
    "Are there any upcoming career events?",
]
RECALL = "Without searching again: what was the job id and company of the first internship you showed me?"
lines: list[str] = []


def say(text: str = "") -> None:
    print(text, flush=True)
    lines.append(text)


def show_tokens(t: dict | None) -> None:
    if not t:
        say("   tokens: (none reported)")
        return
    say(f"   tokens: prompt={t.get('prompt_tokens')} completion={t.get('completion_tokens')} "
        f"total={t.get('tokens_used_total')} context={t.get('context_percent')}% of {t.get('context_window')}"
        + (f"  WARNING: {t['warning_text']}" if t.get("warning") else ""))


def main() -> None:
    client = httpx.Client(base_url=API, timeout=300)
    token = client.post("/auth/student/login", json={"email": "student0001@pair11.test",
                                                      "password": "StudentPass123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    say("Xu Wang | DATA 260 Lab 2 | token tracking, compaction and recall")
    conv = None

    def chat(message: str) -> dict:
        nonlocal conv
        body = {"message": message, "conversation_id": conv}
        reply = client.post("/assistant/chat", json=body, headers=headers).json()
        conv = reply.get("conversation_id", conv)
        say(f"\n>> {message}")
        say("   " + (reply.get("answer") or str(reply)).replace("\n", "\n   "))
        show_tokens(reply.get("tokens"))
        return reply

    for turn in TURNS:
        chat(turn)
    chat("/compact")
    chat(RECALL)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n")
    print(f"\n(saved {OUT})")


if __name__ == "__main__":
    main()
