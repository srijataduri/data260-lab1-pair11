"""Who is calling? Used by every protected route.

Lab 2: a request is accepted only if its JWT is valid AND the session it
points to still exists in Mongo (not logged out, not expired).
The current user is returned as a plain dict (a Mongo document).
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from .config import settings
from .mongo import get_mongo
from .security import find_active_session

bearer_scheme = HTTPBearer()


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail)


def get_current_session(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError:
        raise _unauthorized("Invalid or expired token")

    session_id = payload.get("sid")
    if not isinstance(session_id, str):
        raise _unauthorized("Token has no session")

    session = find_active_session(session_id)
    if session is None:
        raise _unauthorized("Session expired or logged out")
    return session


def _current_user(session: dict, user_type: str, collection: str) -> dict:
    if session["user_type"] != user_type:
        raise _unauthorized(f"{user_type.capitalize()} token required")

    user = get_mongo()[collection].find_one({"id": session["user_id"]}, {"_id": 0})
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"{user_type.capitalize()} not found",
        )
    return user


def get_current_student(session: dict = Depends(get_current_session)) -> dict:
    return _current_user(session, "student", "students")


def get_current_company(session: dict = Depends(get_current_session)) -> dict:
    return _current_user(session, "company", "companies")
