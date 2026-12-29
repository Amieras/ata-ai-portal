import pymupdf
import numpy as np
import pytest

from portal import auth, config, db
from portal.retrieval import Search


class FakeLLM:
    """Returns prepared replies in order, so tests need no key and no internet."""

    def __init__(self, *replies):
        self.replies, self.prompts, self.last_model = list(replies), [], ""

    def ask(self, system, prompt, schema):
        self.prompts.append((system, prompt))
        self.last_model = "fake"
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return schema.model_validate(reply)


class NoEmbedder:
    failed = True

    def encode(self, texts):
        return None


class TinyEmbedder:
    """Knows that 'kecerdasan' and 'intelligence' mean the same. Stands in for the real model."""
    failed = False

    def encode(self, texts):
        rows = [[float("kecerdasan" in t.lower() or "intelligence" in t.lower()), 0.1] for t in texts]
        v = np.array(rows, dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)


def make_pdf(*pages):
    pdf = pymupdf.open()
    for text in pages:
        pdf.new_page().insert_textbox((50, 50, 550, 800), text)
    return pdf.tobytes()


@pytest.fixture(autouse=True)
def portal(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "STORAGE", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "DEMO_ACCOUNTS", [("admin", "pw-a", "admin"), ("public", "pw-p", "public")])
    auth._failures.clear()
    db.init()
    auth.create_demo_accounts()


@pytest.fixture
def admin():
    return auth.login("admin", "pw-a")


@pytest.fixture
def public():
    return auth.login("public", "pw-p")


@pytest.fixture
def search():
    return Search(NoEmbedder())
