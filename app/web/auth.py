import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, status
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.persistence.database import get_db
from app.persistence.models import LoginSession, User

SESSION_COOKIE = "pigbot_session"
SESSION_DURATION = timedelta(days=30)
MIN_PASSWORD_LENGTH = 8

_SCRYPT = {"n": 2**15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024}


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    candidate = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), **_SCRYPT)
    return hmac.compare_digest(candidate, bytes.fromhex(digest))


# Checked when the user does not exist, so both cases take the same time.
_DUMMY_HASH = hash_password(secrets.token_hex())


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.query(User).filter_by(username=username.strip().lower()).one_or_none()
    valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    return user if user and valid else None


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def open_session(db: Session, user: User) -> str:
    now = datetime.now(UTC)
    db.execute(delete(LoginSession).where(LoginSession.expires_at < now))
    token = secrets.token_urlsafe(32)
    db.add(
        LoginSession(
            token_hash=_hash_token(token), user_id=user.id, expires_at=now + SESSION_DURATION
        )
    )
    db.commit()
    return token


def close_session(db: Session, token: str) -> None:
    db.execute(delete(LoginSession).filter_by(token_hash=_hash_token(token)))
    db.commit()


def current_user(
    db: Annotated[Session, Depends(get_db)],
    token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> User:
    session = db.get(LoginSession, _hash_token(token)) if token else None
    if session is None or session.expires_at < datetime.now(UTC):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Entre para continuar.")
    return session.user
