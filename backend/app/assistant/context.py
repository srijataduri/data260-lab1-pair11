"""Context management (Lab 2, Part 6): token tracking and compaction.

Token tracking: after every model call Ollama reports prompt_eval_count
(tokens the model READ, i.e. how full the context window is) and eval_count
(tokens it WROTE). The latest prompt count / NUM_CTX = context percentage.

Compaction: above COMPACT_AT (or on /compact) the stored history is replaced
by one summary message that keeps what later turns need: preferences, jobs,
companies, events, applications (with their ids) and the current request.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .model_client import NUM_CTX, ModelClient

WARN_AT = 0.70        # UI shows a warning above this
COMPACT_AT = 0.75     # history is compacted automatically above this

SUMMARY_PROMPT = """You are compressing a conversation between a student and a career assistant
so it can continue with much less text. Write a summary with exactly these headings:

Preferences:
Jobs:
Companies:
Events:
Applications:
Current request:

Rules:
- Keep every job, event and company that was mentioned WITH its id, e.g. [job id 80].
- Keep what the student asked for, what was saved, and what was declined.
- One short line per item. Write "none" under a heading with nothing to keep.
- Use only information in the conversation below. Do not invent anything.

Conversation:
{transcript}"""

SUMMARY_PREFIX = "Summary of the earlier conversation (compacted):\n"


def estimate_tokens(text: str) -> int:
    """~4 characters per token for English. Used only where Ollama has not
    reported a real count yet (e.g. the size right after compaction)."""
    return max(1, len(text) // 4)


def stats(model_calls: list[dict[str, Any]], previous_total: int = 0) -> dict[str, Any]:
    """Token numbers for the UI after one chat turn."""
    calls = [c for c in model_calls if c]
    prompt_last = calls[-1].get("prompt_tokens", 0) if calls else 0
    completion = sum(c.get("completion_tokens", 0) for c in calls)
    percent = round(100 * prompt_last / NUM_CTX, 1)
    return {
        "model_calls": len(calls),
        "prompt_tokens": prompt_last,                      # context in use now
        "completion_tokens": completion,                   # written this turn
        "tokens_used_total": previous_total + sum(c.get("prompt_tokens", 0) + c.get("completion_tokens", 0) for c in calls),
        "context_window": NUM_CTX,
        "context_percent": percent,
        "warning": percent >= WARN_AT * 100,
        "warning_text": (f"Context is {percent}% full. Older messages will be summarised soon; "
                         "type /compact to do it now.") if percent >= WARN_AT * 100 else None,
    }


def _transcript(messages: list[dict[str, Any]]) -> str:
    lines = []
    for m in messages:
        role, content = m.get("role"), (m.get("content") or "").strip()
        if not content:
            continue
        if role == "tool":
            lines.append(f"[tool result from {m.get('tool_name', 'tool')}]\n{content[:1500]}")
        elif role in {"user", "assistant"}:
            lines.append(f"{role.upper()}: {content}")
    return "\n\n".join(lines)


def compact(messages: list[dict[str, Any]], client: ModelClient, tokens_before: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Replace the history with one summary. Returns (new_messages, record)."""
    transcript = _transcript(messages)
    summary = client.complete([{"role": "user", "content": SUMMARY_PROMPT.format(transcript=transcript)}]).content.strip()
    new_messages = [
        {"role": "user", "content": SUMMARY_PREFIX + summary},
        {"role": "assistant", "content": "Understood. I will use this summary for the rest of the conversation."},
    ]
    record = {
        "at": datetime.now(timezone.utc),
        "messages_before": len(messages),
        "messages_after": len(new_messages),
        "history_chars_before": len(transcript),
        "history_chars_after": sum(len(m["content"]) for m in new_messages),
        # real count from the last model call (includes system prompt + tool schemas)
        "prompt_tokens_before": tokens_before,
        # history part only, estimated; the next turn reports the real prompt size
        "history_tokens_before_est": estimate_tokens(transcript),
        "history_tokens_after_est": sum(estimate_tokens(m["content"]) for m in new_messages),
        "summary": summary,
    }
    return new_messages, record
