"""POST /assistant/chat -- the endpoint the React chat UI calls.

Wire-up only; the thinking lives in assistant/agent.py.
TODO(xu): finish once run_assistant works from the CLI.
"""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_student_id

router = APIRouter(prefix="/assistant", tags=["assistant"])


class ChatRequest(BaseModel):
    message: str
    conversation: list[dict] = []
    auto_approve: bool = False


class ChatResponse(BaseModel):
    answer: str
    conversation: list[dict]
    tool_call_count: int


@router.post("/chat", response_model=ChatResponse)
def chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    student_id: int = Depends(get_current_student_id),
) -> ChatResponse:
    raise NotImplementedError("TODO(xu)")
