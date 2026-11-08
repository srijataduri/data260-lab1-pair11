"""POST /assistant/chat - the endpoint the React chat UI calls.

The reasoning lives in assistant/agent.py. This module is the HTTP boundary,
and it exists to solve the three problems that boundary creates and the CLI
harnesses never had to face.

1. The confirmation gate cannot block on a question over HTTP.
   `confirm_action` wants a synchronous yes/no, but there is no user at the
   other end of a request to ask. So the gate is spread over two calls. On
   the first, a capturing approver records the gated call and declines it;
   the endpoint discards that turn and answers with `pending_confirmation`.
   The UI shows the question, and the client calls again with `confirm`
   true or false. Nothing is written until that second call.

2. Conversation history held by the client is an injection surface.
   If the browser posted the message list back, anyone could forge a
   message with role "tool" asserting that a posting exists, and the model
   would summarise it as fact - an injection that bypasses the database and
   the tools entirely. So history lives here, keyed by an opaque id, and
   the client holds nothing but that id (Lab 2: stored in MongoDB
   `conversations`). This is the same move as keeping
   `student_id` out of the tool schemas: remove the instrument rather than
   instruct the model not to fall for it.

3. One local 4B model cannot serve two requests at once.
   `confirm.set_approver` is module-global, which would race under FastAPI's
   threadpool. A single lock serialises chat turns, which costs nothing
   real: on this hardware the model is a strict bottleneck anyway.
"""

import secrets
import threading
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

import time

from .. import tracing
from ..assistant import confirm, context, memory, prompts
from ..assistant.agent import run_assistant
from ..assistant.model_client import OllamaClient
from ..mongo import get_mongo
from ..assistant.tools import ToolContext
from ..dependencies import bearer_scheme, get_current_student

router = APIRouter(prefix="/assistant", tags=["assistant"])

# Lab 2, Part 3 - session layer: conversations live in MongoDB, not in this
# process. So the student can leave the assistant and come back, and two
# assistant replicas see the same conversation. An idle conversation expires
# after SESSION_TTL (TTL index on expires_at); DELETE /chat/{id} discards it.
MAX_TURNS = 40
SESSION_TTL = timedelta(hours=1)

_lock = threading.Lock()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _load_conversation(conversation_id: str | None, student_id: int) -> dict:
    """Fetch or create this student's conversation document.

    A conversation id belonging to another student is reported as not found
    rather than as forbidden: whether someone else's id exists is not
    something an unauthorised caller should be able to learn.
    """
    coll = get_mongo().conversations
    if conversation_id is None:
        doc = {
            "conversation_id": secrets.token_urlsafe(16),
            "student_id": student_id,
            "messages": [],
            "pending": None,
            "created_at": _now(),
        }
        doc["expires_at"] = _now() + SESSION_TTL
        coll.insert_one(doc)
        return doc

    doc = coll.find_one({"conversation_id": conversation_id, "student_id": student_id,
                         "expires_at": {"$gt": _now()}})
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unknown conversation. Start a new one.",
        )
    return doc


def _save_conversation(doc: dict, **changes) -> None:
    changes["expires_at"] = _now() + SESSION_TTL      # sliding idle timeout
    get_mongo().conversations.update_one(
        {"conversation_id": doc["conversation_id"]}, {"$set": changes}
    )


class ChatRequest(BaseModel):
    message: str = Field(default="", max_length=2000)
    conversation_id: str | None = None
    # null on a normal turn; true or false answers a pending confirmation.
    confirm: bool | None = None


class PendingConfirmation(BaseModel):
    tool: str
    arguments: dict[str, Any]
    question: str


class ChatResponse(BaseModel):
    answer: str
    conversation_id: str
    tool_call_count: int
    pending_confirmation: PendingConfirmation | None = None
    # Lab 2, Part 6: token tracking for the UI (context %, warning above 70%)
    tokens: dict[str, Any] | None = None


def _question_for(tool: str, arguments: dict[str, Any]) -> str:
    kind = str(arguments.get("item_type", "item")).strip().lower()
    item_id = arguments.get("item_id", "?")
    if tool == "save_job_or_event":
        return f"Save {kind} {item_id} to your list?"
    return f"Run {tool} with {arguments}?"


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    student: dict = Depends(get_current_student),
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> ChatResponse:
    # student_id comes from the verified token, never from the request body,
    # so no request can act for another student however it is phrased.
    student_id = student["id"]
    # The tools read Mongo directly; the one write tool calls the student
    # service with this same token (Lab 2).
    tool_ctx = ToolContext(db=get_mongo(), token=credentials.credentials)

    # queue_wait: one local model -> assistant requests wait here for each other
    waited = time.perf_counter()
    _lock.acquire()
    trace = tracing.current()
    if trace is not None:
        trace.add("queue_wait", (time.perf_counter() - waited) * 1000, waited, on="assistant lock")
    try:
        return _chat_locked(payload, student_id, conversation_id_in=payload.conversation_id, tool_ctx=tool_ctx)
    finally:
        _lock.release()


def _chat_locked(payload: "ChatRequest", student_id: int, conversation_id_in: str | None,
                 tool_ctx: ToolContext) -> "ChatResponse":
    session = _load_conversation(conversation_id_in, student_id)
    conversation_id = session["conversation_id"]

    if payload.confirm is None:
        message = payload.message.strip()
        if not message:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="message must not be empty",
            )

        if message.lower() == "/compact":
            return _compact_now(session, conversation_id, reason="command")

        # /memory commands are answered by code, never by the model
        command_reply = memory.handle_memory_command(message, student_id)
        if command_reply is not None:
            _save_conversation(session, pending=None)
            return ChatResponse(answer=command_reply, conversation_id=conversation_id,
                                tool_call_count=0)

        session["pending"] = None
        captured: dict[str, Any] = {}

        def capture(tool_name: str, arguments: dict[str, Any]) -> bool:
            # Record the first gated call and decline it. The turn is
            # thrown away; only the question survives.
            captured.setdefault("tool", tool_name)
            captured.setdefault("arguments", dict(arguments))
            return False

        approver, auto_approve = capture, False
    else:
        if session.get("pending") is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Nothing is awaiting confirmation.",
            )
        message = session["pending"]["message"]
        captured = {}
        approver = (lambda *_: False)
        auto_approve = bool(payload.confirm)
        session["pending"] = None

    previous = list(session["messages"])
    # Layers 1 + 2: rules and this student's learned memory, rebuilt every
    # turn (never stored in the history, so it is always current)
    system_prompt = prompts.hardened() + memory.prompt_block(student_id)
    confirm.set_approver(approver)
    try:
        result = run_assistant(
            message,
            conversation=previous,
            client=OllamaClient(),
            db=tool_ctx,
            student_id=student_id,
            system_prompt=system_prompt,
            auto_approve=auto_approve,
        )
    except RuntimeError as exc:
        # The model is unreachable or timed out. Say so plainly instead
        # of returning a 500 the UI cannot interpret.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"The assistant is unavailable: {exc}",
        ) from exc
    finally:
        confirm.set_approver(None)

    if captured:
        # Leave the history untouched: this turn only produced a
        # question, and nothing was written.
        _save_conversation(session, pending={"message": message, **captured})
        return ChatResponse(
            answer="",
            conversation_id=conversation_id,
            tool_call_count=0,
            pending_confirmation=PendingConfirmation(
                tool=captured["tool"],
                arguments=captured["arguments"],
                question=_question_for(captured["tool"], captured["arguments"]),
            ),
        )

    tokens = context.stats(result.model_calls, session.get("tokens_used_total", 0))
    _save_conversation(
        session, messages=result.conversation[-MAX_TURNS:], pending=None,
        tokens_used_total=tokens["tokens_used_total"], last_tokens=tokens,
    )
    session["messages"] = result.conversation[-MAX_TURNS:]
    session["last_tokens"] = tokens

    answer = result.answer
    if tokens["context_percent"] >= context.COMPACT_AT * 100:
        compacted = _compact_now(session, conversation_id, reason="auto")
        answer += f"\n\n({compacted.answer})"
        tokens = compacted.tokens
    return ChatResponse(
        answer=answer,
        conversation_id=conversation_id,
        tool_call_count=result.tool_call_count,
        tokens=tokens,
    )


def _compact_now(session: dict, conversation_id: str, reason: str) -> ChatResponse:
    """Summarise the stored history and replace it (/compact or automatic)."""
    messages = session.get("messages") or []
    if len(messages) < 2:
        return ChatResponse(answer="Nothing to compact yet.", conversation_id=conversation_id,
                            tool_call_count=0, tokens=session.get("last_tokens"))
    before = (session.get("last_tokens") or {}).get("prompt_tokens", 0)
    new_messages, record = context.compact(messages, OllamaClient(timeout=120), before)
    record["reason"] = reason
    get_mongo().conversations.update_one(
        {"conversation_id": conversation_id},
        {"$set": {"messages": new_messages}, "$push": {"compactions": record}},
    )
    tokens = dict(session.get("last_tokens") or {})
    tokens.update({"warning": False, "warning_text": None, "compacted": True})
    return ChatResponse(
        answer=(f"Compacted the conversation ({reason}): {record['messages_before']} messages -> "
                f"{record['messages_after']}, history about {record['history_tokens_before_est']} -> "
                f"{record['history_tokens_after_est']} tokens (estimated). "
                f"The last request used {before} prompt tokens; the next reply will show the new size."),
        conversation_id=conversation_id, tool_call_count=0, tokens=tokens,
    )


@router.get("/chat/{conversation_id}")
def get_chat(conversation_id: str, student: dict = Depends(get_current_student)) -> dict:
    """Lab 2: lets the UI restore a conversation after the student navigates away."""
    doc = _load_conversation(conversation_id, student["id"])
    visible = [
        {"role": m["role"], "content": m.get("content", "")}
        for m in doc["messages"]
        if m.get("role") in {"user", "assistant"} and m.get("content")
    ]
    return {"conversation_id": conversation_id, "messages": visible,
            "tokens": doc.get("last_tokens"), "compactions": len(doc.get("compactions", []))}


@router.delete("/chat/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def end_chat(
    conversation_id: str,
    student: dict = Depends(get_current_student),
) -> None:
    """Session end: the conversation is discarded."""
    get_mongo().conversations.delete_one(
        {"conversation_id": conversation_id, "student_id": student["id"]}
    )
