"""Uploading and managing PDFs. Text is stored page by page so citations stay exact."""
import hashlib
import re

import pymupdf

from . import auth, config, db, querylog


class DocumentError(Exception):
    """`reason` is a key into the UI text table."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def clean(text: str) -> str:
    text = text.replace("\u00ad", "").replace("\x00", "")
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)      # re-join words split at a line end
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def is_contents_page(text: str, page: int) -> bool:
    """A table of contents matches every keyword but answers nothing, so search skips it."""
    if page > 15:
        return False
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    ends_with_number = sum(bool(re.search(r"(?:^|[\s.])\d{1,3}$", line)) for line in lines)
    has_title = bool(re.search(r"kandungan|contents", text, re.I))
    return ends_with_number >= 8 and (has_title or ends_with_number > 0.6 * len(lines))


def split(text: str) -> list[str]:
    """Overlapping pieces of about CHUNK_CHARS, cut between words. Never crosses a page."""
    text = re.sub(r"\s+", " ", text)
    pieces, start = [], 0
    while start < len(text):
        end = min(start + config.CHUNK_CHARS, len(text))
        if end < len(text):
            end = max(text.rfind(" ", start, end), start + config.CHUNK_CHARS // 2)
        pieces.append(text[start:end].strip())
        if end == len(text):
            break
        start = end - config.CHUNK_OVERLAP
        next_space = text.find(" ", start, end)
        start = next_space + 1 if next_space != -1 else start
    return [p for p in pieces if len(p) > 20]


def add_pdf(user, data: bytes, name: str) -> dict:
    """Read a PDF and store it. Returns page counts, including pages with no text."""
    auth.require_admin(user)
    name = name.strip()
    if not name:
        raise DocumentError("doc_no_name")
    if len(data) > config.MAX_PDF_MB * 1024 * 1024:
        raise DocumentError("doc_too_big")
    if b"%PDF" not in data[:1024]:
        raise DocumentError("doc_not_pdf")
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise DocumentError("doc_locked")
            pages = [clean(page.get_text(sort=False)) for page in pdf]
    except DocumentError:
        raise
    except Exception as e:
        raise DocumentError("doc_not_pdf") from e

    empty = sum(len(text) < 20 for text in pages)
    if empty == len(pages):
        raise DocumentError("doc_scanned")

    digest = hashlib.sha256(data).hexdigest()
    with db.connect() as con:
        if con.execute("SELECT 1 FROM documents WHERE sha256 = ? OR name = ?", (digest, name)).fetchone():
            raise DocumentError("doc_duplicate")
        doc_id = con.execute(
            "INSERT INTO documents (name, sha256, page_count, empty_pages, uploaded_by, uploaded_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (name, digest, len(pages), empty, user.username, querylog.now()),
        ).lastrowid
        for number, text in enumerate(pages, start=1):
            con.execute("INSERT INTO pages VALUES (?, ?, ?)", (doc_id, number, text))
            if not is_contents_page(text, number):
                con.executemany(
                    "INSERT INTO chunks (document_id, page, text) VALUES (?, ?, ?)",
                    [(doc_id, number, piece) for piece in split(text)],
                )
    return {"pages": len(pages), "empty": empty}


def list_all() -> list[dict]:
    with db.connect() as con:
        return [dict(r) for r in con.execute("SELECT * FROM documents ORDER BY name")]


def delete(user, doc_id: int):
    auth.require_admin(user)
    with db.connect() as con:
        con.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
