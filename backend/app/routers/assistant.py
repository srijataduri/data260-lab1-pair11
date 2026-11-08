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
   the client holds nothing but that id. This is the same move as keeping
   `student_id` out of the tool schemas: remove the instrument rather than
   instruct the model not to fall for it.

3. One local 4B model cannot serve two requests at once.
   `confirm.set_approver` is module-global, which would race under FastAPI's
   threadpool. A single lock serialises chat turns, which costs nothing
   real: on this hardware the model is a strict bottleneck anyway.
"""

import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from ..assistant import confirm
from ..assistant.agent import run_assistant
from ..assistant.model_client import OllamaClient
from ..mongo import get_mongo
from ..assistant.tools import ToolContext
from ..dependencies import bearer_scheme, get_current_student

router = APIRouter(prefix="/assistant", tags=["assistant"])

# Turns kept per conversation, sessions kept in total, and how long an idle
# session survives. In-memory on purpose: a restart losing chat history is
# acceptable, a second process serving the same user is not a scenario here.
MAX_TURNS = 40
MAX_SESSIONS = 200
SESSION_TTL_SECONDS = 60 * 60

_lock = threading.Lock()


@dataclass
class _ChatSession:
    student_id: int
    conversation: list[dict[str, Any]] = field(default_factory=list)
    pending: dict[str, Any] | None = None
    touched: float = field(default_factory=time.monotonic)


_sessions: dict[str, _ChatSession] = {}


def _evict() -> None:
    """Drop idle sessions, then the oldest if still over the cap."""
    now = time.monotonic()
    for key in [k for k, s in _sessions.items()
                if now - s.touched > SESSION_TTL_SECONDS]:
        del _sessions[key]
    while len(_sessions) > MAX_SESSIONS:
        oldest = min(_sessions, key=lambda k: _sessions[k].touched)
        del _sessions[oldest]


def _session_for(conversation_id: str | None, student_id: int) -> tuple[str, _ChatSession]:
    """Fetch or create this student's session.

    A conversation id belonging to another student is reported as not found
    rather than as forbidden: whether someone else's id exists is not
    something an unauthorised caller should be able to learn.
    """
    if conversation_id is None:
        _evict()
        key = secrets.token_urlsafe(16)
        _sessions[key] = _ChatSession(student_id=student_id)
        return key, _sessions[key]

    session = _sessions.get(conversation_id)
    if session is None or session.student_id != student_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Unknown conversation. Start a new one.",
        )
    session.touched = time.monotonic()
    return conversation_id, session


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

    with _lock:
        conversation_id, session = _session_for(payload.conversation_id, student_id)

        if payload.confirm is None:
            message = payload.message.strip()
            if not message:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="message must not be empty",
                )
            session.pending = None
            captured: dict[str, Any] = {}

            def capture(tool_name: str, arguments: dict[str, Any]) -> bool:
                # Record the first gated call and decline it. The turn is
                # thrown away; only the question survives.
                captured.setdefault("tool", tool_name)
                captured.setdefault("arguments", dict(arguments))
                return False

            approver, auto_approve = capture, False
        else:
            if session.pending is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Nothing is awaiting confirmation.",
                )
            message = session.pending["message"]
            captured = {}
            approver = (lambda *_: False)
            auto_approve = bool(payload.confirm)
            session.pending = None

        previous = list(session.conversation)
        confirm.set_approver(approver)
        try:
            result = run_assistant(
                message,
                conversation=previous,
                client=OllamaClient(),
                db=tool_ctx,
                student_id=student_id,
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
            session.pending = {"message": message, **captured}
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

        session.conversation = result.conversation[-MAX_TURNS:]
        session.touched = time.monotonic()
        return ChatResponse(
            answer=result.answer,
            conversation_id=conversation_id,
            tool_call_count=result.tool_call_count,
        )


@router.delete("/chat/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def end_chat(
    conversation_id: str,
    student: dict = Depends(get_current_student),
) -> None:
    with _lock:
        session = _sessions.get(conversation_id)
        if session is not None and session.student_id == student["id"]:
            del _sessions[conversation_id]
