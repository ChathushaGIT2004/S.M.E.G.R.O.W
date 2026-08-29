"""Grant/revoke platform-level system administration by user email.

Usage (from backend/):
    python scripts/set_system_admin.py admin@example.com --enable
    python scripts/set_system_admin.py admin@example.com --disable
"""
from __future__ import annotations

import argparse

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.user import User


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("email")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--enable", action="store_true")
    group.add_argument("--disable", action="store_true")
    args = parser.parse_args()

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.email.strip().lower()))
        if user is None:
            raise SystemExit(f"User not found: {args.email}")
        user.is_system_admin = bool(args.enable)
        db.commit()
        print(f"{user.email}: is_system_admin={user.is_system_admin}")


if __name__ == "__main__":
    main()
