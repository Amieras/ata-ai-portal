"""Settings, read once from .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=True)   # .env wins over old values left in the terminal

STORAGE = Path(os.getenv("PORTAL_STORAGE", ROOT / "storage"))
DB_PATH = STORAGE / "portal.db"
CATALOGUE_CSV = ROOT / "data" / "catalogue.csv"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
if GEMINI_API_KEY == "your_key_here":
    GEMINI_API_KEY = ""
GEMINI_MODELS = [
    m.strip()
    for m in os.getenv(
        "GEMINI_MODELS", "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-3.8-flash"
    ).split(",")
    if m.strip()
]

EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

DEMO_ACCOUNTS = [
    (os.getenv("ADMIN_USERNAME", "admin"), os.getenv("ADMIN_PASSWORD", ""), "admin"),
    (os.getenv("PUBLIC_USERNAME", "public"), os.getenv("PUBLIC_PASSWORD", ""), "public"),
]

CHUNK_CHARS = 500        # small pieces make the search precise
CHUNK_OVERLAP = 100
PAGES_FOR_ANSWER = 12    # whole pages handed to the LLM
MAX_QUESTION_CHARS = 1000
MAX_PDF_MB = 50
