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

Logging (1 point, do not skip): one line per tool call with name and
arguments, and the total number of tool calls after each run.

TODO(xu): implement. Keep the counters -- they are the evidence for the
Part C reliability table.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from . import confirm, prompts
from .model_client import ModelClient
from .tools import TOOL_REGISTRY, TOOL_SCHEMAS

MAX_ITERATIONS = 6


@dataclass
class RunResult:
    answer: str
    conversation: list[dict[str, Any]] = field(default_factory=list)
    tool_call_count: int = 0
    tool_calls_made: list[str] = field(default_factory=list)
    failures: list[dict[str, Any]] = field(default_factory=list)
    stopped_at_ceiling: bool = False



def run_assistant(
    user_message: str,
    conversation: list[dict[str, Any]] | None,
    *,
    client: ModelClient,
    db: Session,
    student_id: int,
    system_prompt: str | None = None,
    auto_approve: bool = False,
) -> RunResult:
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt or prompts.hardened()}
    ]
    messages += list(conversation or [])
    messages.append({"role": "user", "content": user_message})

    tool_call_count = 0
    tool_calls_made: list[str] = []  
    answer = ""
    stopped_at_ceiling = False

    for _ in range(MAX_ITERATIONS):
        response = client.complete(messages, TOOL_SCHEMAS)

        # No tool calls -> this is the final answer.
        if not response.tool_calls:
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
            print(f"[tool call {tool_call_count}] {call.name}({call.arguments})")

            func = TOOL_REGISTRY.get(call.name)
            if func is None:
                result = (
                    f"There is no tool named '{call.name}'. The available "
                    f"tools are: {', '.join(TOOL_REGISTRY)}. "
                    "Call one of those instead."
                )
            else:
                approved, refusal = confirm.confirm_action(
                    call.name, call.arguments, auto_approve=auto_approve
                )
                result = refusal if not approved else func(
                    student_id, db, **call.arguments
                )

            messages.append(
                {"role": "tool", "tool_name": call.name, "content": result}
            )
    else:
        stopped_at_ceiling = True
        answer = (
            f"I stopped after {MAX_ITERATIONS} steps without reaching an "
            "answer. Please narrow the request."
        )
        messages.append({"role": "assistant", "content": answer})

    print(f"[tool calls this run] {tool_call_count}")

    return RunResult(
        answer=answer,
        conversation=messages[1:],
        tool_call_count=tool_call_count,
        tool_calls_made=tool_calls_made,
        stopped_at_ceiling=stopped_at_ceiling,
    )