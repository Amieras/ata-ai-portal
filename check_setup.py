"""Run this once after setup: python check_setup.py
Tests the .env file, every Gemini model listed in it, and the search model."""
from pydantic import BaseModel

from portal import config
from portal.llm import GeminiClient, LLMError
from portal.retrieval import Embedder


class Hello(BaseModel):
    reply: str


def main():
    ok = True
    key = config.GEMINI_API_KEY
    print("1. API key in .env:", "found" if key else "MISSING")
    print("   File:", config.ROOT / ".env")
    if key:   # enough to compare with AI Studio without revealing the key
        odd = any(c.isspace() or c in "\"'<>=" for c in key)
        print(f"   Ends with ...{key[-4:]}, {len(key)} characters{', contains spaces or symbols that should not be there' if odd else ''}")
    print("2. Demo accounts:", "found" if all(p for _, p, _ in config.DEMO_ACCOUNTS) else "MISSING")
    models, working = list(config.GEMINI_MODELS), 0
    for model in models:
        config.GEMINI_MODELS[:] = [model]
        try:
            GeminiClient().ask("Reply with a short greeting.", "Hello", Hello)
            print(f"3. {model}: OK")
            working += 1
        except LLMError as e:
            print(f"3. {model}: FAILED ({e.reason})")
    ok = working > 0
    print("4. Loading the search model (about 220 MB the first time)...")
    vectors = Embedder().encode(["kecerdasan buatan", "artificial intelligence", "kek coklat"])
    if vectors is None:
        print("   FAILED. The portal still works, with keyword search only.")
    else:
        same, different = float(vectors[0] @ vectors[1]), float(vectors[0] @ vectors[2])
        print(f"   OK. BM-English match {same:.2f}, unrelated {different:.2f}")
    print("\nReady: streamlit run app.py" if ok else "\nNo Gemini model works yet. Fix the key or GEMINI_MODELS in .env.")


if __name__ == "__main__":
    main()
