"""Hand-built agent loop (Lab 1 Part B, 3 points -- the biggest single item).

No LangChain / LlamaIndex / CrewAI. This file IS the deliverable.

One turn:
  1. messages = [system] + conversation + [user]
  2. response = client.complete(messages, TOOL_SCHEMAS)
  3. no tool_calls -> that is the final answer, return it
  4. tool_calls -> for each call:
       - unknown tool name            -> error string back to the model
       - gated tool                   -> confirm.confirm_action first
       - execute via TOOL_REGISTRY, wrap user-generated text with
         prompts.wrap_untrusted
       - append the assistant message AND one tool message per call
     then loop
  5. stop at MAX_ITERATIONS and return a safe message saying so

Logging (1 point): one line per tool call with name and arguments, and the
total number of tool calls after each run.

Part C reliability: every turn also classifies its failures into the four
classes the assignment names, and a bounded repair path reprompts once with
the specific error. RunResult.failures is the raw material for the
reliability table.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


from . import confirm, guardrails, prompts
from .. import tracing
from .model_client import ModelClient
from .tools import TOOL_REGISTRY, TOOL_SCHEMAS, ToolContext

MAX_ITERATIONS = 6
MAX_REPAIRS = 1

# How a tool reports trouble in its return string.
FAILED_PREFIX = "The tool "      # safe_tool's catch-all
INVALID_HINT = "is not a valid"  # our own argument validation wording

# The four failure classes the assignment asks for.
MALFORMED_ARGUMENTS = "malformed_arguments"
UNKNOWN_TOOL = "unknown_tool"
TEXT_INSTEAD_OF_CALL = "text_instead_of_call"
CHAIN_LOST = "chain_lost"


@dataclass
class RunResult:
    answer: str
    conversation: list[dict[str, Any]] = field(default_factory=list)
    tool_call_count: int = 0
    tool_calls_made: list[str] = field(default_factory=list)
    failures: list[dict[str, Any]] = field(default_factory=list)
    repairs_used: int = 0
    repair_resolved: bool = False
    stopped_at_ceiling: bool = False
    # Lab 2, Part 6
    stop_reason: str = "completed"            # completed | max_iterations | timeout | retry_limit
    iterations: int = 0
    guardrail_events: list[dict[str, Any]] = field(default_factory=list)
    model_calls: list[dict[str, Any]] = field(default_factory=list)   # tokens per call


def run_assistant(
    user_message: str,
    conversation: list[dict[str, Any]] | None,
    *,
    client: ModelClient,
    db: ToolContext,          # Lab 2: Mongo + the student's token (was a SQLAlchemy Session)
    student_id: int,
    system_prompt: str | None = None,
    auto_approve: bool = False,
    repair: bool = True,
    expects_tool: bool = True,
) -> RunResult:
    """expects_tool=False marks a turn where answering in words is correct
    (no tool exists for the request, or it is small talk). Those turns do
    not count as text_instead_of_call and are never repaired - forcing a
    tool call there is what made the model fabricate postings."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt or prompts.hardened()}
    ]
    messages += list(conversation or [])
    messages.append({"role": "user", "content": user_message})

    tool_call_count = 0
    tool_calls_made: list[str] = []
    failures: list[dict[str, Any]] = []
    seen_calls: set[tuple[str, str]] = set()
    repairs_used = 0
    repair_at: int | None = None
    answer = ""
    stopped_at_ceiling = False

    deadline = guardrails.Deadline()                       # G7: whole-request budget
    guardrail_events: list[dict[str, Any]] = []
    model_calls: list[dict[str, Any]] = []
    stop_reason = "completed"

    def note(guardrail: str, outcome: str, detail: str) -> None:
        guardrail_events.append({"guardrail": guardrail, "outcome": outcome, "detail": detail[:200]})

    iterations = 0
    retry_exhausted = False
    for _ in range(MAX_ITERATIONS):
        iterations += 1
        if deadline.expired():
            stop_reason = "timeout"
            note("G7_bounded_execution", "stopped", f"request exceeded {deadline.seconds:.0f}s")
            answer = ("I stopped because this request took too long. "
                      "Please try again or narrow the request.")
            messages.append({"role": "assistant", "content": answer})
            break
        if hasattr(client, "timeout"):
            client.timeout = max(5, int(deadline.remaining()))   # a model call cannot outlive the budget
        try:
            with tracing.span("model_inference", model=getattr(client, "model", "mock")):
                response = client.complete(messages, TOOL_SCHEMAS)
        except RuntimeError as exc:
            if "timed out" not in str(exc):
                raise                                       # model down -> 503 from the router
            stop_reason = "timeout"                         # G7: answer instead of hanging
            note("G7_bounded_execution", "stopped", f"model call timed out: {exc}")
            answer = ("I stopped because this request took too long. "
                      "Please try again or narrow the request.")
            messages.append({"role": "assistant", "content": answer})
            break
        model_calls.append(dict(getattr(response, "usage", {}) or {}))

        if not response.tool_calls:
            # No tool call at all this turn. If nothing was ever called, the
            # model answered from its own head when a tool was required.
            if not tool_calls_made and expects_tool:
                failures.append({
                    "class": TEXT_INSTEAD_OF_CALL,
                    "detail": (response.content or "")[:200],
                })
                if repair and repairs_used < MAX_REPAIRS:
                    repair_at = len(failures)
                    repairs_used += 1
                    print("[repair] no tool was called; reprompting once")
                    messages.append({
                        "role": "user",
                        "content": (
                            "You answered without calling a tool. You have no "
                            "knowledge of this database other than what the "
                            "tools return, so that answer cannot be trusted. "
                            "Call the appropriate tool now."
                        ),
                    })
                    continue
            answer = response.content or "(the model returned an empty answer)"
            messages.append({"role": "assistant", "content": answer})
            break

        # Keep the assistant's own tool-call turn in history, so the model
        # can see what it asked for.
        messages.append(
            response.raw.get("message")
            or {"role": "assistant", "content": response.content}
        )

        for call in response.tool_calls:
            tool_call_count += 1
            tool_calls_made.append(call.name)
            print(guardrails.redact(f"[tool call {tool_call_count}] {call.name}({call.arguments})")[0])

            # Same tool, same arguments, twice in one turn: the model has
            # lost track of what it already did.
            signature = (call.name, repr(sorted(call.arguments.items())))
            if signature in seen_calls:
                failures.append({
                    "class": CHAIN_LOST,
                    "detail": f"repeated {call.name} with identical arguments",
                })
            seen_calls.add(signature)

            func = TOOL_REGISTRY.get(call.name)
            if func is None:
                failures.append({"class": UNKNOWN_TOOL, "detail": call.name})
                note("G1_tool_allowlist", "rejected", call.name)
                result = (
                    f"There is no tool named '{call.name}'. The available "
                    f"tools are: {', '.join(TOOL_REGISTRY)}. "
                    "Call one of those instead."
                )
            else:
                clean_args, invalid = guardrails.validate_call(call.name, call.arguments)   # G2
                if invalid:
                    note("G2_schema_validation", "rejected", invalid)
                    result = invalid
                else:
                    approved, refusal = confirm.confirm_action(
                        call.name, clean_args, auto_approve=auto_approve
                    )
                    if call.name in confirm.GATED_TOOLS:
                        note("G4_confirmation", "approved" if approved else "declined", call.name)
                    if not approved:
                        result = refusal
                    else:
                        with tracing.span("tool_execution", tool=call.name):
                            result = func(student_id, db, **clean_args)

                malformed = (
                    "__malformed__" in call.arguments
                    or (result.startswith(FAILED_PREFIX) and "failed:" in result)
                    or INVALID_HINT in result
                )
                if malformed:
                    failures.append({
                        "class": MALFORMED_ARGUMENTS,
                        "detail": f"{call.name}({call.arguments}) -> {result[:120]}",
                    })
                    if repair and repairs_used < MAX_REPAIRS:
                        repairs_used += 1
                        repair_at = len(failures)
                        print(f"[repair] {call.name} rejected its arguments; "
                              "reprompting once with the error")
                    else:
                        # G7: at most ONE retry for a recoverable tool error
                        retry_exhausted = True

            result, hidden = guardrails.redact(result)          # G6
            if hidden:
                note("G6_redaction", "redacted", f"{hidden} secret(s) in {call.name} result")
            messages.append(
                {"role": "tool", "tool_name": call.name, "content": result}
            )
        if retry_exhausted:
            stop_reason = "retry_limit"
            note("G7_bounded_execution", "stopped",
                 "tool error after the one allowed retry" if repair else "tool error, repair disabled")
            answer = ("I could not complete this request because the tool rejected it again. "
                      "Nothing was changed. Please rephrase the request.")
            messages.append({"role": "assistant", "content": answer})
            break
    else:
        stopped_at_ceiling = True
        stop_reason = "max_iterations"
        note("G7_bounded_execution", "stopped", f"hit the {MAX_ITERATIONS}-iteration ceiling")
        failures.append({
            "class": CHAIN_LOST,
            "detail": f"hit the {MAX_ITERATIONS}-iteration ceiling",
        })
        answer = (
            f"I stopped after {MAX_ITERATIONS} steps without reaching an "
            "answer. Please narrow the request."
        )
        messages.append({"role": "assistant", "content": answer})

    # A repair counts as resolved when nothing failed after it and the
    # model did end up calling a tool.
    repair_resolved = (
        repair_at is not None
        and tool_call_count > 0
        and len(failures) == repair_at
    )

    answer, hidden = guardrails.redact(answer)              # G6 on the final answer too
    if hidden:
        note("G6_redaction", "redacted", f"{hidden} secret(s) in final answer")
        messages[-1] = {"role": "assistant", "content": answer}

    print(f"[tool calls this run] {tool_call_count}")

    return RunResult(
        answer=answer,
        conversation=messages[1:],
        tool_call_count=tool_call_count,
        tool_calls_made=tool_calls_made,
        failures=failures,
        repairs_used=repairs_used,
        repair_resolved=repair_resolved,
        stopped_at_ceiling=stopped_at_ceiling,
        stop_reason=stop_reason,
        iterations=iterations,
        guardrail_events=guardrail_events,
        model_calls=model_calls,
    )
