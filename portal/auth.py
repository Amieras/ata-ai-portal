"""Login and roles. Passwords are stored as salted scrypt hashes, never as text."""
import hashlib
import hmac
import os
import time
from dataclasses import dataclass

from . import config, db

MAX_FAILURES = 5
LOCK_SECONDS = 60
_failures: dict[str, list[float]] = {}


@dataclass(frozen=True)
class User:
    username: str
    role: str


class LockedOut(Exception):
    pass


def _hash(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def create_demo_accounts():
    """Create the accounts named in .env, once. Existing accounts are left alone."""
    with db.connect() as con:
        for username, password, role in config.DEMO_ACCOUNTS:
            if username and password:
                salt = os.urandom(16)
                con.execute(
                    "INSERT OR IGNORE INTO users VALUES (?, ?, ?, ?)",
                    (username, salt, _hash(password, salt), role),
                )


def login(username: str, password: str) -> User | None:
    username = username.strip()
    now = time.time()
    recent = [t for t in _failures.get(username, []) if now - t < LOCK_SECONDS]
    if len(recent) >= MAX_FAILURES:
        raise LockedOut
    with db.connect() as con:
        row = con.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    # Hash even when the user does not exist, so timing does not reveal usernames.
    salt = row["salt"] if row else b"0" * 16
    expected = row["password_hash"] if row else b""
    if hmac.compare_digest(_hash(password, salt), expected):
        _failures.pop(username, None)
        return User(row["username"], row["role"])
    _failures[username] = recent + [now]
    return None


def require_admin(user: User):
    """Checked inside every admin function, not only by hiding menu items."""
    if user.role != "admin":
        raise PermissionError("Admin only")
