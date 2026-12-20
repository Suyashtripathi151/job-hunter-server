"""Set a user's password from the command line (e.g. a forgotten admin password).

Usage (on the VM):
    docker compose exec app python -m app.set_password --email admin@example.com
        (prompts for the new password twice; nothing is echoed or logged)
    docker compose exec -T app python -m app.set_password --email admin@example.com --password-stdin < pw.txt

Every existing session of that user is signed out, same as a password
change from the API. Exits 1 if the user doesn't exist.
"""

from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.models import User
from app.db.session import SessionLocal
from app.services import auth_service

MIN_LENGTH = 8


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    first = getpass.getpass("New password: ")
    if first != getpass.getpass("Repeat new password: "):
        raise SystemExit("Passwords don't match.")
    return first


def main() -> int:
    parser = argparse.ArgumentParser(description="Set a user's password and sign out all their sessions.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password-stdin", action="store_true", help="read the password from the first line of stdin")
    args = parser.parse_args()

    password = _read_password(args.password_stdin)
    if len(password) < MIN_LENGTH:
        print(f"Password must be at least {MIN_LENGTH} characters.", file=sys.stderr)
        return 2

    email = args.email.strip().lower()
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
        if user is None:
            print(f"No user with email {email}.", file=sys.stderr)
            return 1
        user.password_hash = hash_password(password)
        auth_service.revoke_all_sessions(db, user.id)
        db.commit()
        print(f"Password updated for {email} (id={user.id}, role={user.role}); all sessions signed out.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
