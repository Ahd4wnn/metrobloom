"""Setup commands, run on the server: python -m app.cli create-owner --phone 9845012345 --name Asha"""

import argparse
import sys

import pyotp
from sqlalchemy import select

from .alerts import new_key
from .audit import audit
from .db import SessionLocal
from .errors import ApiError
from .models import User
from .security import normalize_phone


def create(role: str, phone: str, name: str) -> str:
    with SessionLocal.begin() as db:
        phone = normalize_phone(phone)
        if db.scalar(select(User).where(User.phone == phone)):
            raise ApiError(409, "phone_taken", "That number already has an account.")
        user = User(phone=phone, name=name, role=role, totp_secret=pyotp.random_base32())
        db.add(user)
        db.flush()
        audit(db, None, f"{role}_created", "user", user.id)
        return user.totp_secret


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="command", required=True)
    for role in ("owner", "admin"):
        c = sub.add_parser(f"create-{role}")
        c.add_argument("--phone", required=True)
        c.add_argument("--name", required=True)
    sub.add_parser("seed-demo")
    sub.add_parser("create-push-key")
    a = p.parse_args()
    if a.command == "create-push-key":
        print(f"PUSH_KEY={new_key()}")
        return
    if a.command == "seed-demo":
        from .demo import seed

        for u in seed():
            print(f"{u.role:9} {u.name:8} {u.phone[3:]}  {u.totp_secret or ''}")
        return
    try:
        key = create(a.command.removeprefix("create-"), a.phone, a.name)
    except ApiError as e:
        sys.exit(e.message)
    print(f"Done. Add this key to the authenticator app now; it is shown only once:\n\n  {key}\n")


if __name__ == "__main__":
    main()
