from datetime import timedelta

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.config import get_settings
from app.core.exceptions import conflict, unauthorized
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    create_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    verify_password,
)
from app.modules.auth import repository as repo
from app.modules.auth.schemas import LoginIn, RegisterIn
from app.shared.utils import utcnow

INVALID_LOGIN = "Invalid email or password"


def public_user(user: dict) -> dict:
    return {k: user[k] for k in ("_id", "email", "fullName", "status", "createdAt")}


def register(db: Database, data: RegisterIn) -> dict:
    now = utcnow()
    doc = {
        "email": data.email.strip().lower(),
        "passwordHash": hash_password(data.password),
        "fullName": data.fullName.strip(),
        "status": "active",
        "tokenVersion": 0,
        "createdAt": now,
        "updatedAt": now,
    }
    try:
        return repo.insert_user(db, doc)
    except DuplicateKeyError:
        raise conflict("EMAIL_TAKEN", "An account with this email already exists") from None


def _issue_session(db: Database, user: dict) -> tuple[str, str]:
    refresh = new_opaque_token()
    expires = utcnow() + timedelta(days=get_settings().refresh_token_days)
    session_id = repo.create_session(db, user["_id"], hash_token(refresh), expires)
    access = create_access_token(str(user["_id"]), user["tokenVersion"], str(session_id))
    return access, refresh


def login(db: Database, data: LoginIn) -> tuple[str, str]:
    user = repo.find_user_by_email(db, data.email.strip().lower())
    if not user:
        verify_password(DUMMY_PASSWORD_HASH, data.password)
        raise unauthorized(INVALID_LOGIN)
    if not verify_password(user["passwordHash"], data.password) or user["status"] != "active":
        raise unauthorized(INVALID_LOGIN)
    return _issue_session(db, user)


def refresh(db: Database, refresh_token: str | None) -> tuple[str, str]:
    if not refresh_token:
        raise unauthorized("Session has ended")
    new_token = new_opaque_token()
    session = repo.rotate_session(db, hash_token(refresh_token), hash_token(new_token))
    if not session:
        raise unauthorized("Session has ended")
    user = repo.find_active_user(db, session["userId"])
    if not user:
        raise unauthorized("Session has ended")
    access = create_access_token(str(user["_id"]), user["tokenVersion"], str(session["_id"]))
    return access, new_token


def logout(db: Database, refresh_token: str | None) -> None:
    if refresh_token:
        repo.revoke_session(db, hash_token(refresh_token))
