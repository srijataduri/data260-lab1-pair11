"""Confirmation gate (Lab 1 Part C, 2 points).

Lives in its own module, as the assignment requires. Nothing in here
imports the agent loop or the tools, so the gate can be tested on its own.

Read-only tools are not gated. Only state-changing tools are.
"""

from typing import Any, Callable

GATED_TOOLS = {"save_job_or_event"}

# Approver hook: set by the chat API (ask the user) or by tests.
# Signature: (tool_name, arguments) -> bool
_approver: Callable[[str, dict[str, Any]], bool] | None = None


def set_approver(fn: Callable[[str, dict[str, Any]], bool] | None) -> None:
    global _approver
    _approver = fn


def _ask_on_terminal(tool_name: str, arguments: dict[str, Any]) -> bool:
    answer = input(f"[confirm] run {tool_name} with {arguments}? [y/N] ")
    return answer.strip().lower() in {"y", "yes"}


def confirm_action(
    tool_name: str,
    arguments: dict[str, Any],
    auto_approve: bool = False,
) -> tuple[bool, str]:
    """Return (approved, message_for_the_model).

    The message is what gets appended as the tool result when the action is
    declined, so it must read as a plain cancellation the model can accept
    without retrying.
    """
    if tool_name not in GATED_TOOLS:
        return True, ""
    if auto_approve:
        return True, ""

    asker = _approver or _ask_on_terminal
    try:
        approved = bool(asker(tool_name, arguments))
    except Exception:
        approved = False

    if approved:
        return True, ""
    return (
        False,
        f"CANCELLED: the student declined, so {tool_name} did not run and "
        "nothing was saved. Reply to the student directly in the second "
        "person, confirm that nothing was saved, and do not call this tool "
        "again for the same item.",
    )
