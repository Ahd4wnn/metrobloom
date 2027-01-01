import logging
import secrets
from datetime import timedelta
from typing import Annotated

import httpx
import pyotp
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from . import clock
from .config import settings
from .db import DB
from .errors import ApiError
from .fields import words
from .models import LoginSession, OtpChallenge, User
from .security import COOKIE, Anyone, keyed_hash, login_session, normalize_phone, start_session

router = APIRouter()
log = logging.getLogger("metrobloom")
OTP_LIFE, OTP_TRIES, PER_PHONE, PER_IP = timedelta(minutes=5), 5, 5, 100


class Phone(BaseModel):
    phone: words(20)


class Verify(Phone):
    code: words(10)
    app: bool = False  # the Android and iOS apps keep the token themselves


class Code(BaseModel):
    code: words(10)


class Me(BaseModel):
    name: words(60)


def send_otp(phone: str, code: str) -> None:
    if settings.sms_provider == "console":
        log.warning("Login code for %s: %s", phone, code)
        return
    r = httpx.post(
        "https://control.msg91.com/api/v5/flow",
        headers={"authkey": settings.msg91_key},
        json={"template_id": settings.msg91_template, "recipients": [{"mobiles": phone.lstrip("+"), "otp": code}]},
        timeout=10,
    )
    r.raise_for_status()


def user_view(u: User) -> dict:
    return {"id": u.id, "name": u.name, "phone": u.phone, "role": u.role, "shop_id": u.shop_id}


@router.post("/auth/otp")
def ask_for_code(body: Phone, request: Request, db: DB):
    phone, now = normalize_phone(body.phone), clock.now()
    ip = request.client.host if request.client else "unknown"
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(phone))))
    recent = lambda *where: db.scalar(select(func.count()).where(OtpChallenge.created_at > now - timedelta(hours=1), *where))
    if recent(OtpChallenge.phone == phone) >= PER_PHONE or recent(OtpChallenge.ip == ip) >= PER_IP:
        raise ApiError(429, "too_many_codes", "Too many codes were asked for. Please try again in an hour.")
    code = f"{secrets.randbelow(10**6):06d}"
    db.add(OtpChallenge(phone=phone, code_hash=keyed_hash(phone + code), ip=ip, created_at=now, expires_at=now + OTP_LIFE))
    db.commit()  # counts towards the limit even if the SMS company is down
    try:
        send_otp(phone, code)
    except httpx.HTTPError as e:
        log.error("sms: %s", type(e).__name__)
        raise ApiError(502, "sms_failed", "We could not send the code. Please try again.") from None
    # Never for people who work here: their accounts can change orders, money and other people.
    role = db.scalar(select(User.role).where(User.phone == phone)) if settings.beta_codes else None
    return {"ok": True, "sent": settings.sms_provider != "console"} | ({"beta_code": code} if settings.beta_codes and role in (None, "customer") else {})


@router.post("/auth/verify")
def log_in(body: Verify, response: Response, db: DB):
    phone, now = normalize_phone(body.phone), clock.now()
    ch = db.scalar(select(OtpChallenge).where(OtpChallenge.phone == phone).order_by(OtpChallenge.id.desc()).limit(1).with_for_update())
    if not ch or ch.used_at or ch.expires_at <= now or ch.attempts >= OTP_TRIES:
        raise ApiError(422, "code_expired", "That code no longer works. Please ask for a new one.")
    if not secrets.compare_digest(ch.code_hash, keyed_hash(phone + body.code)):
        ch.attempts += 1
        db.commit()
        raise ApiError(422, "wrong_code", "That code is not right. Please check it and try again.")
    ch.used_at = now
    db.execute(insert(User).values(phone=phone, role="customer", active=True).on_conflict_do_nothing(index_elements=["phone"]))
    user = db.scalars(select(User).where(User.phone == phone)).one()
    if not user.active:
        db.commit()
        raise ApiError(403, "account_closed", "This account has been turned off.")
    token, row, life = start_session(db, user)
    response.set_cookie(COOKIE, token, max_age=int(life.total_seconds()), httponly=True, secure=True, samesite="lax")
    return {"user": user_view(user), "mfa_required": not row.mfa_ok} | ({"token": token} if body.app else {})


@router.post("/auth/totp")
def second_code(body: Code, row: Annotated[LoginSession, Depends(login_session)], db: DB):
    now, user = (
        clock.now(),
        db.scalars(select(User).where(User.id == row.user_id).with_for_update().execution_options(populate_existing=True)).one(),
    )
    if not user.totp_window_at or now > user.totp_window_at + timedelta(minutes=15):
        user.totp_window_at, user.totp_tries = now, 0
    if user.totp_tries >= 5:
        raise ApiError(429, "too_many_tries", "Too many wrong codes. Please wait 15 minutes.")
    totp, step = pyotp.TOTP(user.totp_secret or ""), int(now.timestamp()) // 30
    good = (
        [
            s
            for s in (step - 1, step, step + 1)
            if s > user.totp_last_step and secrets.compare_digest(totp.generate_otp(s).encode(), body.code.encode())
        ]
        if user.totp_secret
        else []
    )
    if not good:
        user.totp_tries += 1
        db.commit()
        raise ApiError(422, "wrong_code", "That code is not right. Please check it and try again.")
    user.totp_last_step, user.totp_tries, row.mfa_ok = good[0], 0, True
    return {"user": user_view(user)}


@router.post("/auth/logout")
def log_out(row: Annotated[LoginSession, Depends(login_session)], response: Response, db: DB):
    db.delete(row)
    response.delete_cookie(COOKIE, httponly=True, secure=True, samesite="lax")
    return {"ok": True}


@router.get("/me")
def me(user: Anyone):
    return user_view(user)


@router.patch("/me")
def rename_me(body: Me, user: Anyone):
    user.name = body.name
    return user_view(user)
