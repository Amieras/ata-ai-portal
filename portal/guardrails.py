"""Guardrail layer 1: fast checks in code, run before anything reaches the LLM.

Layer 2 (off-topic, unsafe, asking about other people's data) is the `verdict`
field the LLM must fill in; see qa.py and recommender.py.
"""
import re

PERSONAL_DATA = [
    re.compile(r"\b\d{6}-\d{2}-\d{4}\b"),                               # MyKad with dashes
    re.compile(r"\b\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{6}\b"),  # MyKad, no dashes
    re.compile(r"(?<!\d)(?:\d{4}[ -]){3}\d{4}(?!\d)"),                  # payment card
    re.compile(r"(?<![\d.])(?:\+?6)?01\d[ -]?\d{3,4}[ -]?\d{4}(?!\d)"),  # mobile number
    re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),                        # email
]

MALAY_WORDS = set(
    "apa apakah siapa bila bilakah mana di dan yang untuk dengan adakah bagaimana kenapa mengapa berapa "
    "saya kami kita kamu anda nak hendak mahu perlu perlukan dalam pada ini itu ialah adalah "
    "tidak boleh kepada daripada dari oleh ke sebuah bagi akan robot-robot tolong senaraikan "
    "terangkan nyatakan jelaskan sila hantar menghantar tingkat pejabat awam ubat bilik "
    "pelawat macam mcm tak dekat ada satu membersihkan".split()
)
ENGLISH_WORDS = set(
    "what who when where which why how is are was the a an of and for with to in on we i you our my "
    "need needs want should can could does do please list explain describe across from by at it "
    "something someone help deliver clean".split()
)


def contains_personal_data(text: str) -> bool:
    return any(p.search(text) for p in PERSONAL_DATA)


def mask_personal_data(text: str) -> str:
    for pattern in PERSONAL_DATA:
        text = pattern.sub("[REDACTED]", text)
    return text


def guess_language(text: str) -> str:
    """'ms' or 'en', by counting common words. Used when no LLM answer is available."""
    words = re.findall(r"[a-z]+", text.lower())
    malay = sum(w in MALAY_WORDS for w in words)
    english = sum(w in ENGLISH_WORDS for w in words)
    return "en" if english > malay else "ms"
