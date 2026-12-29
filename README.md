# ATA AI Advisory Portal

A small AI portal for Agensi Teknologi Awam (ATA), a fictional Malaysian public agency.

- **Document Q&A:** ask about uploaded PDFs in Bahasa Melayu or English. Every answer shows the document name, page number and the supporting sentence. If the documents have no answer, the portal says so.
- **Solution recommender:** describe a need in plain language and get the top 3 products from an 18-product catalogue, with reasons and honest warnings. Vague needs get one clarifying question first.
- **Two roles, a query log and guardrails.**

## Demo video

[Watch the demo (Google Drive)](https://drive.google.com/drive/folders/1HAZMwkxWOlHKIZ2dfHXZOi6RhxHoqVYg?usp=share_link)

## Setup

You need Python 3.12 or 3.13 and a free Gemini API key from https://aistudio.google.com/apikey.

```bash
git clone https://github.com/Amieras/ata-ai-portal.git
cd ata-ai-portal
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
```

Open `.env`, paste your key after `GEMINI_API_KEY=`, then:

```bash
python check_setup.py              # tests the key and downloads the search model (about 220 MB, once)
streamlit run app.py               # opens http://localhost:8501
```

**First use**

1. On the landing page, choose **Ke log masuk Admin / Go to Admin log in**. The demo usernames and passwords are in `.env`.
2. Open **Urus dokumen / Manage documents** and upload the PDFs listed under [Documents used](#documents-used). The first upload takes longest.
3. Ask questions, or log out and log in as the Public user.

Run the tests (no key or internet needed): `pytest`

## Documents used

The Q&A PDFs and `catalogue.csv` were not attached to the assessment email. They were requested on 27 December 2026 and had not arrived by submission, so this build was set up with publicly available copies. The catalogue was typed in from the table in the brief. To use the official files, delete these in **Manage documents** and upload the originals; no code changes are needed.

| Document | Language | Copy used |
|---|---|---|
| Garis Panduan Pengadaptasian AI Sektor Awam (JDN, 2025) | BM | [JDN](https://dasar.jdn.gov.my/search-d/download-file/380/1974dc043923c87497e040acd0a23d38) |
| National Guidelines on AI Governance and Ethics (MOSTI, 2024) | English | [Canterbury Christ Church University repository](https://repository.canterbury.ac.uk/item/99ywz/national-guidelines-on-ai-governance-and-ethics) |
| MyDIGITAL Blueprint (EPU, 2021) | BM | [MDBC](https://www.mdbc.com.my/wp-content/uploads/2021/02/Rangka-Tindakan-Blueprint-Ekonomi-Digital-Malaysia.pdf) |
| MyDIGITAL Blueprint (EPU, 2021) | English | [AIPA](https://aipalync.org/document/view/309) |

## Architecture

```mermaid
flowchart TD
    U[Public user / Admin] --> UI[Streamlit UI: login and roles]
    UI --> G{Code guardrail:<br/>personal data?}
    G -- yes --> R[Polite refusal]
    G -- no --> Q[Document Q&A]
    G -- no --> S[Recommender]

    Q --> Q1[LLM: classify, detect language,<br/>write BM + English search queries]
    Q1 --> Q2[Hybrid search:<br/>keywords + multilingual embeddings]
    Q2 --> Q3[LLM: answer from the 12 best pages<br/>and the page after each,<br/>with exact quotes]
    Q3 --> Q4{Code: is each quote<br/>really on that page?<br/>One retry}
    Q4 -- yes --> A[Answer + document + page]
    Q4 -- no --> N[Not in the documents]

    S --> S1[LLM: extract requirements,<br/>rate fit of all 18 products]
    S1 -- vague --> C[One clarifying question]
    S1 --> S2[Code: score = fit x 10 - penalties]
    S2 --> S3[LLM: explain the top 3]

    A & N & R & C & S3 --> L[(SQLite: query log)]
    UI -- Admin only --> D[Upload PDF: text stored per page] --> DB[(SQLite: pages, chunks, vectors)]
    DB --> Q2
```

| File | Job |
|---|---|
| `app.py` | Pages and forms only |
| `portal/qa.py` | Q&A pipeline and citation check |
| `portal/recommender.py` | Requirement extraction, scoring, reasons |
| `portal/retrieval.py` | Keyword search, embeddings, rank fusion |
| `portal/documents.py` | PDF reading, splitting, storage |
| `portal/guardrails.py` | Personal-data checks, masking, language guess |
| `portal/auth.py`, `querylog.py`, `db.py` | Login and roles, log, database |
| `portal/llm.py` | The only file that calls Gemini |
| `portal/style.py` | Colours, type and layout |
| `portal/text.py` | All interface text in both languages |

## Design decisions

- **Citations are checked by code, not trusted.** The LLM must copy a supporting sentence from each source. If that sentence is not on the cited page, the source is dropped. No valid source means no answer.
- **Text never crosses a page boundary** when it is split, so page numbers stay exact. Search uses small pieces, but the LLM reads the whole page for context.
- **Questions are searched in both languages,** because a Malay question may be answered only in an English document.
- **The LLM judges meaning; Python handles facts.** The LLM rates how well a product's purpose fits. Python checks lift, weight, setting, budget, language and time against the CSV, so a wrong spec cannot be invented. Penalties are in one table at the top of `recommender.py`.
- **SQLite and in-memory search instead of a vector database.** A few hundred pages do not need another service, and setup stays short.

## Models and tools

- LLM: Google Gemini, free tier. Models are listed in `.env` and tried in order when one is over its limit.
- Embeddings: `paraphrase-multilingual-MiniLM-L12-v2`, run locally with fastembed.
- Python, Streamlit, PyMuPDF, SQLite, Pydantic, pytest. Typeface: Atkinson Hyperlegible Next, designed for easy reading (open licence, bundled in `static/`).
- AI coding assistant: Claude, used to help write and test the code.

## Known limitations

- Scanned PDFs need OCR first. Pages without text are reported at upload.
- Page numbers are PDF page numbers, which can differ from the number printed on the page.
- Text inside images and complex tables may be missed or read out of order.
- Each question stands alone; follow-ups such as "explain more" are not linked to the previous answer.
- Checking that a quote exists does not prove the answer interprets it correctly.
- The personal-data check covers common Malaysian formats (MyKad, mobile, email, card). Names and addresses rely on the LLM.
- On Intel Macs the search model is not installed, because its runtime no longer supports them; keyword search is used.
- The free tier has daily limits. If the search model cannot be downloaded, the portal continues with keyword search and tells the Admin.
- Automated tests use a stand-in for the LLM, so they check the logic and not the quality of Gemini's answers.
- Demo login only: no self-registration or password reset, and refreshing the browser logs you out.

See [SECURITY_NOTE.md](SECURITY_NOTE.md) for what a real ministry would need.
