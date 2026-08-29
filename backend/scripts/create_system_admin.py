"""Provision the dedicated SMEGROW System Administrator account.

Run from backend/:
  python scripts/create_system_admin.py --email admin@smegrow.local --name "System Administrator"

The script prompts for a password and intentionally refuses to promote an
existing ordinary business-user account. System administrators should use a
separate platform identity with no BusinessUser membership.
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.domains.identity.authentication.credential_crypto import hash_password
from app.models.auth_credential import AuthCredential
from app.models.business_user import BusinessUser
from app.models.user import User


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", default="SMEGROW System Administrator")
    args = parser.parse_args()

    email = args.email.strip().lower()
    password = getpass.getpass("Administrator password: ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        raise SystemExit("Passwords do not match.")
    if len(password) < 12:
        raise SystemExit("Use at least 12 characters for a system administrator password.")

    with SessionLocal() as db:
        existing = db.scalar(select(User).where(func.lower(User.email) == email))
        if existing is not None:
            if str(getattr(existing, "account_type", "USER")).upper() == "SYSTEM_ADMIN":
                credential = db.scalar(select(AuthCredential).where(AuthCredential.user_id == existing.user_id, AuthCredential.is_primary.is_(True)))
                if credential is None:
                    credential = AuthCredential(user_id=existing.user_id, password_hash=hash_password(password), is_primary=True, is_verified=True)
                    db.add(credential)
                else:
                    credential.password_hash = hash_password(password)
                    credential.is_verified = True
                    credential.failed_login_attempt = 0
                    credential.locked_until = None
                existing.status = "ACTIVE"
                db.commit()
                print(f"Updated SYSTEM_ADMIN account #{existing.user_id}: {email}")
                return
            raise SystemExit("That email already belongs to a normal SMEGROW user. Use a separate administrator email.")

        user = User(name=args.name.strip(), email=email, status="ACTIVE", account_type="SYSTEM_ADMIN")
        db.add(user)
        db.flush()
        db.add(AuthCredential(user_id=user.user_id, password_hash=hash_password(password), is_primary=True, is_verified=True))
        db.commit()
        print(f"Created SYSTEM_ADMIN account #{user.user_id}: {email}")
        print("This identity has no business membership and can sign in only through the System Admin app.")


if __name__ == "__main__":
    main()
