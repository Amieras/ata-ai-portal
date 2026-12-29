"""The web interface. All logic lives in portal/; this file only draws pages."""
import html
import re

import pandas as pd
import streamlit as st

from portal import auth, config, db, documents, qa, querylog, recommender, style
from portal.llm import GeminiClient
from portal.retrieval import Search
from portal.text import t

st.set_page_config(page_title="ATA AI Advisory Portal", page_icon="static/logo.svg", layout="wide",
                   initial_sidebar_state="collapsed")
st.html(style.BASE)


@st.cache_resource
def services():
    """Created once and shared by all sessions."""
    db.init()
    auth.create_demo_accounts()
    return GeminiClient(), Search()


llm, search = services()
state = st.session_state
state.setdefault("ui", "ms")
state.setdefault("user", None)
state.setdefault("chat", [])
state.setdefault("rec", {})


def L(key: str) -> str:
    return t(key, state.ui)


def language_switch():
    choice = st.segmented_control(
        "Bahasa / Language", ["ms", "en"], default=state.ui, key="ui_choice", label_visibility="collapsed",
        format_func={"ms": "Bahasa Melayu", "en": "English"}.get,
    )
    if choice and choice != state.ui:
        state.ui = choice
        st.rerun()


def login_form(role: str):
    """Each entrance accepts only its own role."""
    with st.form(f"login_{role}"):
        username = st.text_input(L("username"))
        password = st.text_input(L("password"), type="password")
        if not st.form_submit_button(L("login"), type="primary"):
            return
    try:
        user = auth.login(username, password)
    except auth.LockedOut:
        st.error(L("login_locked"))
        return
    if user is None:
        st.error(L("login_failed"))
    elif user.role != role:
        st.error(L("wrong_door_admin" if user.role == "admin" else "wrong_door_public"))
    else:
        state.user = user
        st.query_params.clear()
        st.rerun()


def landing_page():
    """Public log in, with a button to the separate Admin log in page (?login=admin)."""
    admin = st.query_params.get("login") == "admin"
    st.html(style.LANDING + (style.ADMIN_DOOR if admin else ""))
    with st.container(key="landing"):
        left, right = st.columns([57, 43], gap=None)
    with left.container(key="hero"):
        st.html(style.AGENCY.format(agency=L("agency"), fictional=L("fictional")))
        st.html(f"<h1>{L('admin_title' if admin else 'title')}</h1><p>{L('admin_intro' if admin else 'landing_intro')}</p>")
        if not admin:
            st.html(style.SHEET.format(page=L("page")))
    with right.container(key="entry"):
        language_switch()
        st.title(L("admin_login" if admin else "public_login"), anchor=False)
        if not any(password for _, password, _ in config.DEMO_ACCOUNTS):
            st.error(L("no_accounts"))
        login_form("admin" if admin else "public")
        with st.container(key="admin_door"):
            if admin:
                if st.button(L("back_public"), icon=":material/arrow_back:"):
                    st.query_params.clear()
                    st.rerun()
            else:
                st.write(L("admin_question"))
                if st.button(L("admin_go"), icon=":material/shield_person:"):
                    st.query_params["login"] = "admin"
                    st.rerun()


def show_exchange(question: str, result: qa.Result):
    """The question, then the answer beside the evidence it rests on."""
    st.html(f'<div class="question">{html.escape(question)}</div>')
    if result.status != "answered":
        kind = "refused" if result.status.startswith("refused") else ""
        st.html(f'<div class="verdict {kind}">{html.escape(result.answer)}</div>')
        return
    left, right = st.columns([7, 5], gap="large")
    left.markdown(result.answer)
    for s in result.sources:
        right.html(
            f'<div class="evidence"><div class="doc">[{s.number}] {html.escape(s.document)}</div>'
            f'<div class="page"><b>{s.page}</b><span>{t("page", result.language)}</span></div>'
            f'<div class="quote"><mark>{html.escape(s.quote)}</mark></div></div>'
        )


def qa_page():
    st.title(L("nav_qa"))
    st.write(L("qa_intro"))
    with st.expander(L("available")):
        for doc in documents.list_all():
            st.markdown(f"- {doc['name']} ({doc['page_count']} {L('pages')})")
    for question, result in state.chat:
        show_exchange(question, result)
    if question := st.chat_input(L("qa_placeholder"), max_chars=config.MAX_QUESTION_CHARS):
        st.html(f'<div class="question">{html.escape(question)}</div>')
        with st.spinner(L("searching")):
            result = qa.ask(state.user, question, llm, search)
        state.chat.append((question, result))
        st.rerun()


def comparison(picks: list[recommender.Pick], language: str) -> str:
    """The top 3 side by side, so each row compares one fact. Everything is escaped."""
    def T(key):
        return t(key, language)

    def row(label, cells):
        tds = "".join(f'<td class="{"best" if i == 0 else ""}">{c}</td>' for i, c in enumerate(cells))
        return f"<tr><th scope='row'>{T(label)}</th>{tds}</tr>"

    def fact(key, value, p):
        """Mark a fact in the row where the product falls short."""
        failed = T(f"warn_{key}") in p.warnings
        return f'<span class="problem">{html.escape(value)}</span>' if failed else html.escape(value)

    heads = "".join(
        f'<th scope="col" class="{"best" if i == 1 else ""}"><span class="place">{T(f"place_{i}")}</span>'
        f'<span class="name">{html.escape(p.product["name"])}</span>'
        f'<span class="kind">{html.escape(p.product["category"])}, {p.product["id"]}</span></th>'
        for i, p in enumerate(picks, start=1)
    )
    rows = [
        row("score", [f'{p.score}/100<div class="bar"><i style="width:{p.score}%"></i></div>' for p in picks]),
        row("why", [html.escape(p.reason) for p in picks]),
        row("watch_out", [
            "<ul>" + "".join(f'<li class="problem">{html.escape(w)}</li>' for w in p.warnings) + "</ul>"
            if p.warnings else T("nothing_to_flag") for p in picks]),
        row("price", [fact("budget", recommender.price_text(p.product), p) for p in picks]),
        row("lead_time", [fact("lead_time", f"{p.product['lead_time_weeks']:g} {T('weeks')}", p) for p in picks]),
        row("payload", [fact("payload", f"{p.product['payload_kg']:g} kg", p) for p in picks]),
        row("runtime", [fact("runtime", f"{p.product['runtime_h']:g} {T('hours')}", p) for p in picks]),
        row("lift", [fact("lift", T("yes" if p.product["lift"] == "Yes" else "no"), p) for p in picks]),
        row("setting", [fact("setting", p.product["setting"], p) for p in picks]),
        row("languages", [fact("language", p.product["languages"].replace("/", ", "), p) for p in picks]),
    ]
    return ('<div class="scroll" tabindex="0"><table class="compare"><colgroup><col class="label"><col class="first"><col><col></colgroup>'
            f'<thead><tr><td></td>{heads}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def recommend_page():
    st.title(L("nav_recommend"))
    st.write(L("rec_intro"))
    rec = state.rec
    if not rec:
        with st.form("need"):
            need = st.text_area(L("rec_need"), placeholder=L("rec_placeholder"), max_chars=config.MAX_QUESTION_CHARS)
            if st.form_submit_button(L("rec_button"), type="primary") and need.strip():
                with st.spinner(L("rec_working")):
                    state.rec = {"need": need, "result": recommender.recommend(state.user, need, llm)}
                st.rerun()
        return

    st.html(f'<div class="question">{html.escape(rec["need"])}</div>')
    result = rec["result"]
    if result.status == "clarify":
        with st.form("clarify"):
            st.markdown(f"**{t('rec_one_question', result.language)}**")
            st.write(result.message)
            answer = st.text_input(t("rec_your_answer", result.language), max_chars=config.MAX_QUESTION_CHARS)
            if st.form_submit_button(t("rec_continue", result.language), type="primary") and answer.strip():
                full = f"{rec['need']}\n{result.message}\n{answer}"
                with st.spinner(L("rec_working")):
                    state.rec = {"need": f"{rec['need']}\n{answer}",
                                 "result": recommender.recommend(state.user, full, llm, already_clarified=True)}
                st.rerun()
    elif result.picks:
        if result.message:
            st.info(result.message)
        st.html(comparison(result.picks, result.language))
    else:
        st.html(f'<div class="verdict refused">{html.escape(result.message)}</div>')
    if st.button(L("rec_reset")):
        state.rec = {}
        st.rerun()


def documents_page():
    auth.require_admin(state.user)
    st.title(L("nav_documents"))
    for kind, message in state.pop("notices", []):
        getattr(st, kind)(message)

    st.subheader(L("upload_title"))
    files = st.file_uploader("PDF", type="pdf", accept_multiple_files=True,
                             key=f"files_{state.get('upload_round', 0)}", label_visibility="collapsed")
    if files:
        st.caption(L("upload_help"))
        names = [
            st.text_input(f"{L('doc_name')} ({f.name})", re.sub(r"[_\s]+", " ", f.name.rsplit(".", 1)[0]), key=f.file_id)
            for f in files
        ]
        if st.button(L("upload_button"), type="primary"):
            notices = []
            with st.spinner(L("indexing")):
                for f, name in zip(files, names):
                    try:
                        info = documents.add_pdf(state.user, f.getvalue(), name)
                    except documents.DocumentError as e:
                        notices.append(("error", f"{f.name}: {L(e.reason)}"))
                        continue
                    notices.append(("success", L("doc_saved").format(name=name, **info)))
                    if info["empty"]:
                        notices.append(("warning", L("doc_empty_pages").format(name=name, **info)))
                search.refresh()
            if search.embedder.failed:
                notices.append(("warning", L("keyword_only")))
            state.notices = notices
            state.upload_round = state.get("upload_round", 0) + 1
            st.rerun()

    st.subheader(L("current_docs"))
    docs = documents.list_all()
    if not docs:
        st.info(L("none_yet"))
    for doc in docs:
        with st.container(border=True):
            left, right = st.columns([5, 1], vertical_alignment="center")
            left.markdown(f"**{doc['name']}**")
            left.caption(f"{doc['page_count']} {L('pages')}, {doc['uploaded_by']}, {doc['uploaded_at']}")
            with right.popover(L("delete")):
                st.write(L("delete_sure"))
                if st.button(L("delete_yes"), key=f"delete_{doc['id']}", type="primary"):
                    documents.delete(state.user, doc["id"])
                    st.rerun()


def log_page():
    st.title(L("nav_log"))
    rows = querylog.read(state.user)     # raises PermissionError for non-admins
    if not rows:
        st.info(L("log_empty"))
        return
    table = pd.DataFrame(rows)
    if wanted := st.text_input(L("log_filter")).strip().lower():
        table = table[table.apply(lambda r: wanted in " ".join(map(str, r)).lower(), axis=1)]
    table = table.reset_index(drop=True)
    shown = table.rename(columns={c: L(f"col_{c}") for c in table.columns})
    st.caption(L("log_detail"))
    event = st.dataframe(shown, hide_index=True, on_select="rerun", selection_mode="single-row")
    if event.selection.rows and event.selection.rows[0] < len(table):
        row = table.iloc[event.selection.rows[0]]
        with st.container(border=True):
            for column in table.columns:
                st.markdown(f"**{L(f'col_{column}')}**")
                st.text(row[column] or "-")
    csv = shown.map(querylog.safe_for_spreadsheet).to_csv(index=False).encode("utf-8-sig")
    st.download_button(L("log_download"), csv, "query_log.csv", "text/csv")


if state.user is None:
    landing_page()
    st.stop()

pages = [
    st.Page(qa_page, title=L("nav_qa"), icon=":material/menu_book:", url_path="ask", default=True),
    st.Page(recommend_page, title=L("nav_recommend"), icon=":material/smart_toy:", url_path="recommend"),
]
if state.user.role == "admin":
    pages += [
        st.Page(documents_page, title=L("nav_documents"), icon=":material/upload_file:", url_path="documents"),
        st.Page(log_page, title=L("nav_log"), icon=":material/history:", url_path="log"),
    ]
st.html(style.APP)
st.logo("static/logo.svg", size="large")
page = st.navigation(pages, position="top")
who, switch, leave = st.columns([6, 2.9, 1.5], vertical_alignment="center")
who.html(f'<div class="who">{L("role_" + state.user.role)} ({html.escape(state.user.username)})</div>')
with switch:
    language_switch()
if leave.button(L("logout"), width="stretch"):
    state.clear()
    st.rerun()
page.run()
