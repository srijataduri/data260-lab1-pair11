"""Agent guardrails that were missing after Lab 1 (Lab 2, Part 6).

  G2 schema validation  validate_call()  - every call checked against its typed
                                           JSON schema BEFORE the tool runs;
                                           extra or malformed arguments rejected
  G6 privacy / secrets  redact()         - tokens, password hashes, API keys
                                           removed from tool results, answers, logs
  G7 bounded execution  Deadline         - one time budget for the whole request
                                           (MAX_ITERATIONS and MAX_REPAIRS=1 are
                                           already in agent.py)

The other guardrails live where they already were:
  G1 allowlist      agent.py   (unknown tool name -> error back to the model)
  G3 authorization  dependencies.py + owner filters in every route + tools take
                    student_id from the session, never from the model
  G4 read/write     confirm.py (state-changing tools need explicit confirmation)
  G5 injection      prompts.wrap_untrusted
  G8 no invention   tools.py   (explicit no-match messages)
"""

from __future__ import annotations

import copy
import re
import time
from typing import Any

from jsonschema import Draft7Validator

from .tools import TOOL_SCHEMAS

# ------------------------------------------------------------------ G2 schemas

DATE_PATTERN = r"^\d{4}-\d{2}-\d{2}$"
DATE_FIELDS = {"deadline_before", "date_from", "date_to"}


def _strict(schema: dict) -> dict:
    """The schema the model sees, plus: no extra properties, dates must be YYYY-MM-DD."""
    strict = copy.deepcopy(schema)
    strict["additionalProperties"] = False
    for name, prop in strict.get("properties", {}).items():
        if name in DATE_FIELDS:
            prop["pattern"] = DATE_PATTERN
    return strict


VALIDATORS = {
    t["function"]["name"]: Draft7Validator(_strict(t["function"]["parameters"]))
    for t in TOOL_SCHEMAS
}
PROPERTIES = {t["function"]["name"]: t["function"]["parameters"]["properties"] for t in TOOL_SCHEMAS}


def _normalize(tool: str, args: dict[str, Any]) -> dict[str, Any]:
    """Lossless fixes only, so a correct value in the wrong JSON type is not
    rejected: "4000" -> 4000, "true" -> true, "7" -> 7, "Internship" -> "internship".
    Anything that is not clearly the same value is left alone and fails validation."""
    out = dict(args)
    for name, value in args.items():
        prop = PROPERTIES.get(tool, {}).get(name)
        if not prop or not isinstance(value, str):
            continue
        text = value.strip()
        kind = prop.get("type")
        if kind == "integer" and re.fullmatch(r"-?\d+", text):
            out[name] = int(text)
        elif kind == "number" and re.fullmatch(r"-?\d+(\.\d+)?", text):
            out[name] = float(text)
        elif kind == "boolean" and text.lower() in {"true", "false"}:
            out[name] = text.lower() == "true"
        elif "enum" in prop and text.lower() in prop["enum"]:
            out[name] = text.lower()
    return out


def validate_call(tool: str, args: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Return (clean_args, None) or (None, error message for the model).

    The error wording contains "is not a valid", which agent.py already treats
    as a malformed call -> the bounded repair path (one retry) kicks in.
    """
    if "__malformed__" in args:
        return None, (f"The arguments for {tool} is not a valid JSON object: "
                      f"{str(args['__malformed__'])[:120]}. Call {tool} again with valid JSON.")
    clean = _normalize(tool, args)
    errors = sorted(VALIDATORS[tool].iter_errors(clean), key=lambda e: list(e.path))
    if not errors:
        return clean, None
    problems = "; ".join(
        f"{'/'.join(map(str, e.path)) or 'arguments'}: {e.message}" for e in errors[:3]
    )
    allowed = ", ".join(PROPERTIES[tool]) or "none"
    return None, (f"This call to {tool} is not a valid call: {problems}. "
                  f"Allowed arguments: {allowed}. Fix the arguments and call {tool} again.")


# ------------------------------------------------------------------- G6 redact

REDACTIONS = [
    (re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]+"), "[REDACTED JWT]"),
    (re.compile(r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}"), "[REDACTED PASSWORD HASH]"),
    (re.compile(r"(?i)\b(bearer)\s+[\w.\-]{16,}"), r"\1 [REDACTED TOKEN]"),
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{16,}"), "[REDACTED API KEY]"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED AWS KEY]"),
    (re.compile(r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|token)(\s*[:=]\s*)(\S+)"),
     r"\1\2[REDACTED]"),
]


def redact(text: str) -> tuple[str, int]:
    """Return (clean text, number of redactions)."""
    count = 0
    for pattern, replacement in REDACTIONS:
        text, n = pattern.subn(replacement, text)
        count += n
    return text, count


# ------------------------------------------------------------------- G7 budget

REQUEST_TIMEOUT_SECONDS = 180      # whole assistant request, all model + tool calls


class Deadline:
    def __init__(self, seconds: float = REQUEST_TIMEOUT_SECONDS):
        self.seconds = seconds
        self.end = time.monotonic() + seconds

    def remaining(self) -> float:
        return self.end - time.monotonic()

    def expired(self) -> bool:
        return self.remaining() <= 0
