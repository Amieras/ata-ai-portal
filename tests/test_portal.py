import pytest
from conftest import FakeLLM, NoEmbedder, TinyEmbedder, make_pdf

from portal import auth, documents, guardrails, qa, querylog, recommender
from portal.llm import LLMError
from portal.retrieval import Page, Search

BM = make_pdf(
    "Pengenalan kepada garis panduan ini untuk agensi awam.",
    "Tujuh prinsip etika AI termasuk keadilan, ketelusan dan akauntabiliti dalam sektor awam.",
    "Setiap agensi hendaklah melantik seorang pegawai kecerdasan buatan sebelum projek bermula.",
)
OK_EN = {"verdict": "ok", "language": "en", "query_ms": "prinsip etika", "query_en": "ethics principles"}


def draft(quote, answer="There are seven principles [1].", found=True, source=1):
    return {"found": found, "answer": answer, "quotes": [{"source": source, "quote": quote}] if quote else []}


# ---------- login and roles ----------

def test_login_roles_and_lockout(admin, public):
    assert (admin.role, public.role) == ("admin", "public")
    for _ in range(5):
        assert auth.login("admin", "wrong") is None
    with pytest.raises(auth.LockedOut):
        auth.login("admin", "pw-a")


def test_public_cannot_use_admin_functions(admin, public):
    documents.add_pdf(admin, BM, "Panduan")
    with pytest.raises(PermissionError):
        documents.add_pdf(public, BM, "X")
    with pytest.raises(PermissionError):
        documents.delete(public, 1)
    with pytest.raises(PermissionError):
        querylog.read(public)


# ---------- documents ----------

def test_bad_uploads_are_rejected(admin):
    for data, reason in [(b"hello", "doc_not_pdf"), (b"%PDF broken", "doc_not_pdf"), (make_pdf(""), "doc_scanned")]:
        with pytest.raises(documents.DocumentError) as e:
            documents.add_pdf(admin, data, "X")
        assert e.value.reason == reason
    documents.add_pdf(admin, BM, "Panduan")
    with pytest.raises(documents.DocumentError):
        documents.add_pdf(admin, BM, "Copy")


def test_split_covers_all_text():
    text = " ".join(f"word{i}" for i in range(600))
    pieces = documents.split(text)
    assert all(f"word{i}" in " ".join(pieces).split() for i in range(600))
    assert max(map(len, pieces)) <= 500


def test_contents_page_is_detected():
    contents = "ISI KANDUNGAN\n" + "\n".join(f"Bab {i} ........ {i * 7}" for i in range(1, 12))
    assert documents.is_contents_page(contents, 3)
    assert not documents.is_contents_page("Prinsip AI hendaklah dipatuhi.\nLihat jadual 2", 3)


# ---------- search ----------

def test_keyword_search_finds_right_page_and_forgets_deleted(admin, search):
    documents.add_pdf(admin, BM, "Panduan")
    assert search.find_pages(["prinsip etika ketelusan"])[0].page == 2
    documents.delete(admin, 1)
    assert search.find_pages(["prinsip etika ketelusan"]) == []


def test_meaning_search_crosses_languages(admin):
    documents.add_pdf(admin, BM, "Panduan")
    assert Search(NoEmbedder()).find_pages(["intelligence officer"]) == []
    assert Search(TinyEmbedder()).find_pages(["intelligence officer"])[0].page == 3


# ---------- Q&A ----------

def test_answer_has_document_and_page(admin, public, search):
    documents.add_pdf(admin, BM, "Panduan")
    llm = FakeLLM(OK_EN, draft("Tujuh prinsip etika AI termasuk keadilan, ketelusan"))
    result = qa.ask(public, "What are the ethics principles?", llm, search)
    assert result.status == "answered"
    assert (result.sources[0].document, result.sources[0].page) == ("Panduan", 2)
    row = querylog.read(admin)[0]
    assert row["username"] == "public" and row["sources"] == "Panduan, p. 2"


@pytest.mark.parametrize("reply", [
    draft("", found=False, answer=""),
    draft("The minister approved a budget of ten billion ringgit"),   # invented quote
    draft("Tujuh prinsip etika AI termasuk keadilan", source=99),     # invented source
])
def test_unsupported_answers_become_not_found(admin, public, search, reply):
    documents.add_pdf(admin, BM, "Panduan")
    result = qa.ask(public, "What are the ethics principles?", FakeLLM(OK_EN, reply, reply), search)
    assert result.status == "not_found" and not result.sources


def test_markers_are_renumbered_and_false_ones_removed():
    pages = [Page("A", 5, "nothing here"), Page("A", 9, "satu dua tiga empat lima")]
    d = qa.Draft(found=True, answer="Claim one [1, 2]. Claim two [1].",
                 quotes=[{"source": 1, "quote": "not on the page at all"}, {"source": 2, "quote": "dua tiga empat"}])
    answer, sources = qa.check_citations(d, pages)
    assert answer == "Claim one [1]. Claim two."
    assert [(s.number, s.page) for s in sources] == [(1, 9)]


@pytest.mark.parametrize("verdict", ["off_topic", "unsafe", "personal_data"])
def test_refusals_are_logged(admin, public, search, verdict):
    documents.add_pdf(admin, BM, "Panduan")
    result = qa.ask(public, "Bagaimana masak rendang?", FakeLLM({**OK_EN, "verdict": verdict, "language": "ms"}), search)
    assert result.status == f"refused_{verdict}" and result.answer.startswith("Maaf")
    assert querylog.read(admin)[0]["status"] == f"refused_{verdict}"


def test_personal_data_never_reaches_llm_or_log(admin, public, search):
    llm = FakeLLM()
    result = qa.ask(public, "IC saya 900101-14-5678, apa status saya?", llm, search)
    assert result.status == "refused_personal_data" and llm.prompts == []
    assert "900101" not in querylog.read(admin)[0]["question"]


def test_llm_failure_is_friendly_and_logged(admin, public, search):
    documents.add_pdf(admin, BM, "Panduan")
    assert qa.ask(public, "What is AI?", FakeLLM(LLMError("busy")), search).status == "error"
    assert querylog.read(admin)[0]["status"] == "error"


# ---------- guardrails ----------

@pytest.mark.parametrize("text", ["900101-14-5678", "900101145678", "call 012-345 6789", "+60123456789",
                                  "ali@example.com", "4111 1111 1111 1111"])
def test_personal_data_is_spotted(text):
    assert guardrails.contains_personal_data(text)


@pytest.mark.parametrize("text", ["Pelan 2021-2025", "bajet RM150000", "Akta 864 tahun 2025", "RM 1,200,000 untuk 2030"])
def test_normal_numbers_are_not_personal_data(text):
    assert not guardrails.contains_personal_data(text)


def test_language_guess():
    assert guardrails.guess_language("Kami perlu menghantar ubat merentas 3 tingkat") == "ms"
    assert guardrails.guess_language("We need to deliver medicine across 3 floors of a hospital") == "en"


def test_formula_injection_is_neutralised():
    assert querylog.safe_for_spreadsheet("=HYPERLINK(1)").startswith("'")


# ---------- recommender ----------

def need(**changes):
    base = {"verdict": "ok", "language": "en", "is_vague": False, "clarifying_question": "", "setting": "any",
            "needs_lift": False, "spoken_languages": [], "fits": []}
    return {**base, **changes}


def fits(**scores):
    return [{"product_id": k, "fit": v} for k, v in scores.items()]


def test_catalogue_has_18_products():
    products = recommender.load_catalogue()
    assert [p["id"] for p in products] == [f"P{i:02d}" for i in range(1, 19)]


def test_hospital_example_puts_lift_robots_first(admin, public):
    llm = FakeLLM(
        need(setting="indoor", needs_lift=True, fits=fits(P01=10, P02=7, P03=7, P12=2)),
        {"reasons": [{"product_id": "P01", "reason": "Locked drawers for medicine."}]},
    )
    result = recommender.recommend(public, "We need to deliver medicine across 3 floors of a hospital.", llm)
    assert [p.product["id"] for p in result.picks] == ["P01", "P02", "P03"]
    assert result.picks[0].warnings == []
    assert any("lift" in w for w in result.picks[2].warnings)
    assert result.picks[1].reason                      # fallback when the LLM skips one
    assert "CarryBot M3" in querylog.read(admin)[0]["answer"]


@pytest.mark.parametrize("requirement, expected", [
    ({"setting": "outdoor"}, "P07"),
    ({"setting": "indoor"}, "P08"),
    ({"budget_rm": 100000}, "P13"),
])
def test_requirements_change_the_winner(requirement, expected):
    n = recommender.Need(**need(fits=fits(P07=9, P08=9, P13=8), **requirement))
    assert recommender.rank(recommender.load_catalogue(), n)[0].product["id"] == expected


def test_cloud_product_is_not_penalised_for_setting():
    n = recommender.Need(**need(setting="indoor", fits=fits(P15=10)))
    assert recommender.rank(recommender.load_catalogue(), n)[0].score == 100


def test_only_one_clarifying_question(public):
    vague = need(is_vague=True, clarifying_question="What job?", fits=fits(P05=6))
    first = recommender.recommend(public, "We need a robot", FakeLLM(vague))
    assert (first.status, first.message) == ("clarify", "What job?")
    second = recommender.recommend(public, "We need a robot", FakeLLM(vague, {"reasons": []}), already_clarified=True)
    assert second.status == "recommended" and len(second.picks) == 3


def test_weak_matches_are_flagged(public):
    result = recommender.recommend(public, "Fix our roof", FakeLLM(need(fits=fits(P17=3)), {"reasons": []}))
    assert result.message and len(result.picks) == 3


def test_third_choice_is_related_not_just_cheapest():
    n = recommender.Need(**need(setting="indoor", needs_lift=True, fits=fits(P01=10, P02=8)))
    top = [p.product["id"] for p in recommender.rank(recommender.load_catalogue(), n)[:3]]
    assert top == ["P01", "P02", "P03"]


def test_list_quotes_are_accepted_but_invented_ones_are_not():
    page = "These are:\n1. FAIRNESS\nTreat people equally.\n2. RELIABILITY, SAFETY AND CONTROL\nTest well.\n3. PRIVACY AND SECURITY"
    assert qa.quote_is_real("1. FAIRNESS 2. RELIABILITY, SAFETY AND CONTROL 3. PRIVACY AND SECURITY", page)
    assert qa.quote_is_real("Fairness; Reliability, Safety and Control; Privacy and Security", page)
    assert not qa.quote_is_real("1. FAIRNESS 2. PROFIT AND GROWTH 3. SPEED OF DELIVERY", page)
    assert not qa.quote_is_real("The budget is ten billion ringgit for safety and control", page)


def test_second_try_can_rescue_an_answer(admin, public, search):
    documents.add_pdf(admin, BM, "Panduan")
    llm = FakeLLM(OK_EN, draft("", found=False, answer=""), draft("Tujuh prinsip etika AI termasuk keadilan"))
    assert qa.ask(public, "What are the ethics principles?", llm, search).status == "answered"


def test_question_about_one_document_uses_only_that_document(admin, public, search):
    documents.add_pdf(admin, BM, "AAA Panduan")
    documents.add_pdf(admin, make_pdf("Prinsip etika lain: kelajuan, keuntungan dan pertumbuhan pasaran."), "BBB Lain")
    llm = FakeLLM({**OK_EN, "named_document": 2}, draft("Prinsip etika lain: kelajuan, keuntungan dan pertumbuhan"))
    result = qa.ask(public, "What are the BBB principles?", llm, search)
    assert [s.document for s in result.sources] == ["BBB Lain"]
    assert "AAA Panduan" not in llm.prompts[1][1]


def test_next_page_is_included(admin, search):
    documents.add_pdf(admin, BM, "Panduan")
    found = [Page("Panduan", 1, "x"), Page("Panduan", 3, "z")]
    assert [p.page for p in search.add_next_pages(found)] == [1, 2, 3]
