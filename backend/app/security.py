import hashlib
import hmac
import re
import secrets
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from . import clock
from .config import settings
from .db import DB
from .errors import ApiError
from .models import LoginSession, User

COOKIE = "mb_session"
SECOND_FACTOR = ("owner", "admin")


def normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    m = re.fullmatch(r"(?:91|0)?([6-9]\d{9})", digits)
    if not m:
        raise ApiError(422, "bad_phone", "Enter a 10-digit Indian mobile number.")
    return "+91" + m[1]


def keyed_hash(value: str) -> str:
    """For short secrets such as login codes: useless to anyone without the server's key."""
    return hmac.new(settings.secret_key.encode(), value.encode(), hashlib.sha256).hexdigest()


def start_session(db: Session, user: User) -> tuple[str, LoginSession, timedelta]:
    token, life = secrets.token_urlsafe(32), timedelta(days=30) if user.role == "customer" else timedelta(hours=12)
    row = LoginSession(
        token_hash=hashlib.sha256(token.encode()).hexdigest(),
        user_id=user.id,
        mfa_ok=not settings.authenticator or user.role not in SECOND_FACTOR,
        expires_at=clock.now() + life,
    )
    db.add(row)
    return token, row, life


def login_session(request: Request, db: DB) -> LoginSession:
    """Logged in, but the owner or admin may still owe the second code."""
    bearer = request.headers.get("authorization", "")
    token = bearer[7:] if bearer.startswith("Bearer ") else request.cookies.get(COOKIE, "")
    row = db.get(LoginSession, hashlib.sha256(token.encode()).hexdigest()) if token else None
    if not row or row.expires_at <= clock.now() or not row.user.active:
        raise ApiError(401, "login_needed", "Please log in.")
    return row


def current_user(row: Annotated[LoginSession, Depends(login_session)]) -> User:
    if not row.mfa_ok:
        raise ApiError(403, "mfa_required", "Enter the code from your authenticator app.")
    return row.user


def optional_user(request: Request, db: DB) -> User | None:
    try:
        return current_user(login_session(request, db))
    except ApiError:
        return None


def require(*roles: str):
    def check(user: Annotated[User, Depends(current_user)]) -> User:
        if user.role not in roles:
            raise ApiError(403, "not_allowed", "Your account cannot do this.")
        return user

    return Depends(check)


def own_shop(user: User, shop_id: int) -> None:
    """The owner acts for any shop. A manager acts only for their own."""
    if user.role != "owner" and user.shop_id != shop_id:
        raise ApiError(
            403, "other_shop", "Only this order's own shop can do that." if user.role == "manager" else "Your account cannot do this."
        )


Login = Annotated[LoginSession, Depends(login_session)]
Anyone = Annotated[User, Depends(current_user)]
Customer = Annotated[User, require("customer")]
Owner = Annotated[User, require("owner")]
Staff = Annotated[User, require("owner", "manager")]
Rider = Annotated[User, require("rider")]
Admin = Annotated[User, require("admin")]
