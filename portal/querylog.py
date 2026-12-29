"""The query log: who asked what, when, the answer and its sources."""
import re
from datetime import datetime, timedelta, timezone

from . import auth, db
from .guardrails import mask_personal_data

MALAYSIA = timezone(timedelta(hours=8))


def now() -> str:
    return datetime.now(MALAYSIA).strftime("%Y-%m-%d %H:%M:%S")


def add(user, feature, question, answer, sources, status, model=""):
    """Personal data is masked before anything is saved."""
    with db.connect() as con:
        con.execute(
            "INSERT INTO query_log (time, username, feature, question, answer, sources, status, model)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (now(), user.username, feature, mask_personal_data(question),
             mask_personal_data(answer), sources, status, model),
        )


def read(user) -> list[dict]:
    auth.require_admin(user)
    with db.connect() as con:
        rows = con.execute(
            "SELECT time, username, feature, question, answer, sources, status, model"
            " FROM query_log ORDER BY id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def safe_for_spreadsheet(value):
    """Stop a logged question such as '=HYPERLINK(...)' from running as a formula in Excel."""
    value = str(value)
    return "'" + value if re.match(r"^\s*[=+\-@]", value) else value
