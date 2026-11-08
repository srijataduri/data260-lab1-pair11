import secrets
from datetime import datetime, timedelta, timezone

from jose import jwt
from passlib.context import CryptContext

from .config import settings
from .mongo import get_mongo


password_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
)


def hash_password(password: str) -> str:
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_context.verify(password, password_hash)


def create_session(user_type: str, user_id: int) -> str:
    """Log in: store a session in Mongo and return a JWT that points to it.

    The JWT alone cannot be revoked before it expires. Storing the session
    server-side means logout (or the TTL index) really ends it.
    """
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.access_token_minutes)
    session_id = secrets.token_urlsafe(32)

    get_mongo().sessions.insert_one(
        {
            "session_id": session_id,
            "user_type": user_type,      # "student" or "company"
            "user_id": user_id,
            "created_at": now,
            "expires_at": expires_at,    # TTL index deletes the doc after this
        }
    )

    payload = {
        "sub": f"{user_type}:{user_id}",
        "sid": session_id,
        "exp": expires_at,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def find_active_session(session_id: str) -> dict | None:
    """Return the session only if it exists and has not expired.

    The TTL monitor runs about once a minute, so the expiry is also
    checked here instead of trusting that the doc is already gone.
    """
    return get_mongo().sessions.find_one(
        {"session_id": session_id, "expires_at": {"$gt": datetime.now(timezone.utc)}}
    )


def delete_session(session_id: str) -> None:
    """Log out."""
    get_mongo().sessions.delete_one({"session_id": session_id})
