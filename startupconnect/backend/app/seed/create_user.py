"""Create (or promote) a staff account from the command line.

Used to bootstrap the first administrator in production data mode, where no demo accounts exist.
The password is read interactively (or from SC_NEW_USER_PASSWORD for automation); it is never
accepted as a command-line argument, so it does not end up in shell history.

    python -m app.seed.create_user --email admin@your-university.example --name "Platform Admin" --role admin
"""
from __future__ import annotations

import argparse
import getpass
import os
import sys

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password, validate_password_strength
from app.models import Role, User, utcnow
from app.services.audit import audit
from app.services.notifications.service import get_prefs

ROLES = ("admin", "reviewer", "institution_admin", "user")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--email", required=True)
    ap.add_argument("--name", default="Administrator")
    ap.add_argument("--role", choices=ROLES, default="admin")
    a = ap.parse_args(argv)
    email = a.email.strip().lower()

    db = SessionLocal()
    try:
        role_id = db.scalar(select(Role.id).where(Role.name == a.role))
        if role_id is None:
            print("Roles are missing: run `python -m app.seed.seed --no-demo` (or alembic + seed) first.", file=sys.stderr)
            return 2
        user = db.scalar(select(User).where(User.email == email))
        if user:
            user.role_id = role_id
            audit(db, None, "user.role_changed_cli", "user", str(user.id), {"role": a.role})
            db.commit()
            print(f"Existing account {email} now has role '{a.role}'.")
            return 0
        password = os.environ.get("SC_NEW_USER_PASSWORD") or getpass.getpass("Password: ")
        if not os.environ.get("SC_NEW_USER_PASSWORD") and getpass.getpass("Repeat password: ") != password:
            print("Passwords do not match.", file=sys.stderr)
            return 1
        problem = validate_password_strength(password)
        if problem:
            print(problem, file=sys.stderr)
            return 1
        user = User(email=email, password_hash=hash_password(password), full_name=a.name, role_id=role_id,
                    email_verified=True, is_demo=False, consent_privacy_at=utcnow(), consent_version="2026-12")
        db.add(user)
        db.flush()
        get_prefs(db, user.id)
        audit(db, None, "user.created_cli", "user", str(user.id), {"role": a.role})
        db.commit()
        print(f"Created {a.role} account {email}.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
