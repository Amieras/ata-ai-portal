"""The visual design: one maroon, one highlighter yellow used only to mark evidence."""
import base64

BASE = """<style>
:root {--maroon: #6B1530; --ink: #1E1B26; --muted: #4A4754; --rule: #C9C8D2; --mist: #F2F2F6; --marker: #FFDF5D;}

h1, h2, h3, .wide {letter-spacing: -.01em;}
h1 {font-size: 2.2rem !important; font-weight: 680 !important; line-height: 1.12 !important;}
h3 {font-size: 1.2rem !important; font-weight: 650 !important;}
textarea:focus-visible, input:focus-visible {outline: none !important;}
:is(a, button, [tabindex]):focus-visible {outline: 3px solid var(--marker) !important; outline-offset: 2px;}
.stButton button, .stFormSubmitButton button, .stDownloadButton button {min-height: 2.75rem; padding-inline: 1.25rem; font-weight: 600;}
.stTextInput input {min-height: 2.75rem;}
[data-testid="stMarkdownContainer"] :is(p, li) {line-height: 1.65;}
[data-testid="stWidgetLabel"] p {font-size: 1rem;}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {color: var(--muted) !important; opacity: 1 !important; font-size: .95rem;}
</style>"""

APP = """<style>
header[data-testid="stHeader"] {background: var(--maroon); height: 4.25rem;}
header[data-testid="stHeader"] :is(a, span, button, p) {color: #fff !important;}
header[data-testid="stHeader"] a {border-radius: 0; background: transparent !important; opacity: .82;}
header[data-testid="stHeader"] a:hover {opacity: 1;}
header[data-testid="stHeader"] a[aria-current="page"] {opacity: 1; box-shadow: inset 0 -3px 0 var(--marker);}
[data-testid="stMainBlockContainer"] {max-width: 1160px; padding-top: 5.6rem;}
[data-testid="stBottomBlockContainer"] {max-width: 1160px;}
.who {color: var(--muted); font-size: 1rem; padding-top: .55rem;}

/* One question, its answer and its evidence */
.question {font-size: 1.3rem; font-weight: 620;
  line-height: 1.35; border-top: 2px solid var(--ink); padding-top: 1rem; margin-top: 1.25rem; max-width: 46rem;}
.evidence {border: 1px solid var(--rule); background: #fff; padding: 1rem 1.1rem 1.1rem; margin-bottom: .75rem;
  display: grid; grid-template-columns: 1fr auto; gap: .2rem 1rem;}
.evidence .doc {font-weight: 640; line-height: 1.35;}
.evidence .page {text-align: right; line-height: 1; color: var(--maroon);}
.evidence .page b {display: block; font-size: 1.75rem; font-weight: 680;}
.evidence .page span {font-size: .88rem; color: var(--muted);}
.evidence .quote {grid-column: 1 / -1; line-height: 1.75; margin-top: .4rem;}
.evidence mark {background: var(--marker); color: var(--ink); padding: .12em .2em; box-decoration-break: clone; -webkit-box-decoration-break: clone;}
.verdict {border-left: 6px solid var(--rule); background: var(--mist); padding: 1rem 1.2rem; max-width: 46rem; line-height: 1.5;}
.verdict.refused {border-color: var(--maroon);}

/* Product comparison */
.scroll {overflow-x: auto;}
.compare {width: 100%; min-width: 780px; border-collapse: collapse; table-layout: fixed; line-height: 1.45;}
.compare col.label {width: 8.5rem;} .compare col.first {width: 38%;}
.compare :is(th, td) {text-align: left; vertical-align: top; padding: .8rem 1rem; border: 0; border-bottom: 1px solid var(--rule);}
.compare tbody th {font-weight: 500; color: var(--muted); padding-left: 0;}
.compare thead :is(th, td) {vertical-align: bottom; border-bottom: 2px solid var(--ink); padding-block: 1.1rem;}
.compare .best {background: var(--mist);}
.compare thead .best {background: var(--maroon); color: #fff;}
.compare .place {font-size: .9rem; font-weight: 500;}
.compare .name {font-size: 1.3rem; font-weight: 670; line-height: 1.2; display: block; margin: .15rem 0;}
.compare .best .name {font-size: 1.75rem;}
.compare .kind {font-weight: 400; font-size: .92rem;}
.compare .bar {height: 8px; background: #DCDBE3; margin-top: .45rem;}
.compare .bar i {display: block; height: 100%; background: var(--maroon);}
.compare .problem {color: #9A3412; font-weight: 600;}
.compare ul {margin: 0; padding-left: 1.1rem;}
@media (max-width: 640px) {h1 {font-size: 1.8rem !important;} .compare thead th.best .name {font-size: 1.4rem;}}
</style>"""

LANDING = """<style>
header[data-testid="stHeader"] {display: none;}
.stApp {background: linear-gradient(90deg, var(--maroon) 0 57%, #fff 57%);}
[data-testid="stMainBlockContainer"] {max-width: none; min-height: 100vh; padding: 2.4rem 0 2rem;}
.st-key-hero {padding: 0 5vw 0 5vw; color: #fff;}
.st-key-hero h1 {color: #fff; font-size: clamp(2.6rem, 5vw, 4.6rem) !important; line-height: 1.02 !important;
  max-width: 11ch; padding: 0; margin: 11vh 0 1.4rem;}
.st-key-hero p {color: #F3E4E8; font-size: 1.12rem; line-height: 1.55; max-width: 34rem;}
.st-key-hero .agency {display: flex; align-items: center; gap: .9rem; font-weight: 600; line-height: 1.3;}
.st-key-hero .agency small {display: block; font-weight: 400; color: #E3C9D0; font-size: .95rem;}
.st-key-hero .agency img {width: 34px; flex: none;}
.st-key-entry {padding: 0 6vw 0 4vw; max-width: 34rem;}
.st-key-entry h1 {font-size: 1.9rem !important; padding-top: 9vh;}
.st-key-entry [data-testid="stForm"] {border: 0; padding: 0;}
.st-key-entry [data-testid="stForm"] button[kind="primaryFormSubmit"] {width: 100%;}
.st-key-entry .st-key-admin_door {border-top: 1px solid var(--rule); margin-top: 1.4rem; padding-top: 1.4rem;}

/* A page with its evidence marked: what the portal does, drawn */
.sheet {position: relative; width: min(27rem, 100%); background: #fff; margin-top: 3.2rem; padding: 1.8rem 1.8rem 2.2rem;
  clip-path: polygon(0 0, calc(100% - 2.6rem) 0, 100% 2.6rem, 100% 100%, 0 100%);}
.sheet::after {content: ""; position: absolute; top: 0; right: 0; width: 2.6rem; height: 2.6rem; background: #C9A9B3;}
.sheet i {display: block; height: .5rem; background: #DEDDE5; margin-bottom: .8rem;}
.sheet i.hit {height: 1.35rem; background: var(--marker); margin: -.1rem -.4rem .75rem;}
.sheet b {position: absolute; right: 1.8rem; bottom: 1rem; color: var(--maroon); font-weight: 650;}

@media (max-width: 800px) {
  .stApp {background: #fff;}
  [data-testid="stMainBlockContainer"] {padding-top: 0;}
  .st-key-landing [data-testid="stHorizontalBlock"] {flex-direction: column;}
  .st-key-landing [data-testid="stColumn"] {width: 100% !important; flex: none !important;}
  .st-key-hero {background: var(--maroon); padding: 1.5rem 1.5rem 2rem;}
  .st-key-hero h1 {margin: 2rem 0 .8rem; font-size: 2.4rem !important;}
  .sheet {display: none;}
  .st-key-entry {padding: 1.25rem 1.5rem 2rem; max-width: none;}
  .st-key-entry h1 {padding-top: .5rem;}
}
</style>"""

# The admin entrance turns the colours round, so staff can tell at a glance where they are.
ADMIN_DOOR = """<style>
.stApp {background: linear-gradient(90deg, var(--ink) 0 57%, #fff 57%);}
.st-key-hero p {color: #DAD9E1;} .st-key-hero .agency small {color: #BDBBC8;}
@media (max-width: 800px) {.stApp {background: #fff;} .st-key-hero {background: var(--ink);}}
</style>"""

MARK = base64.b64encode(
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 36 40"><path d="M4 4h20l8 8v24H4z" fill="#fff"/>'
    b'<path d="M24 4v8h8z" fill="#C9A9B3"/><path d="M9 20h18v5H9z" fill="#FFDF5D"/>'
    b'<path d="M9 14h11v2H9zM9 29h14v2H9z" fill="#6B1530"/></svg>'
).decode()
AGENCY = """<div class="agency"><img alt="" src="data:image/svg+xml;base64,""" + MARK + \
    """"><div>{agency}<small>{fictional}</small></div></div>"""

SHEET = """<div class="sheet" aria-hidden="true"><i style="width:46%"></i><i style="width:92%"></i><i style="width:86%"></i>
<i class="hit" style="width:88%"></i><i style="width:90%"></i><i style="width:58%"></i><b>{page} 12</b></div>"""
