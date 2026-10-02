"""Who is the current student?

Part B tools must NEVER take student_id as a model-supplied argument -- that
is exactly the "reveal another student's information" injection in Part C.
The server decides the identity; the tools receive it.

For now the identity comes from an X-Student-Id header (dev only). When
Srija's JWT login lands, replace the body of get_current_student_id and
nothing else changes.
"""

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from . import models
from .database import get_db


def get_current_student_id(
    x_student_id: int | None = Header(default=None, alias="X-Student-Id"),
    db: Session = Depends(get_db),
) -> int:
    if x_student_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing X-Student-Id header (dev auth).",
        )
    exists = db.get(models.Student, x_student_id)
    if exists is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unknown student id.",
        )
    return x_student_id
