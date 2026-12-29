# Security note: making this ready for a real ministry

This demo runs on one computer and sends questions and document pages to Google's free Gemini service, whose terms allow use of that data to improve products. That is acceptable for public documents only.

## 1. Data residency
- Classify documents before upload. Allow only open documents until the hosting is approved for higher levels.
- Host the app, database and backups in Malaysia, in a government data centre or an approved cloud region.
- Replace the free LLM with a model hosted in that environment, or a paid service with a contract covering location, retention and no training. Only `portal/llm.py` changes.
- Encrypt data in transit (TLS) and at rest, with keys held by the ministry.

## 2. Access control
- Replace demo passwords with the ministry's single sign-on and multi-factor authentication.
- Split Admin into separate roles: document manager, log auditor and system administrator.
- Restrict documents by department, and apply that rule in the search itself so restricted text never reaches the LLM.
- *Already here:* salted password hashes, login lockout, and role checks inside admin functions as well as in the menu.

## 3. Audit trail
- Record logins, uploads, deletions and log exports, as well as questions.
- Send logs to a separate append-only store, so an administrator cannot edit them. Set a retention period.
- *Already here:* user, time, question, answer, sources, outcome and model for every query, including refusals.

## 4. Personal data
- The Personal Data Protection Act 2010 does not apply to the federal and state governments, but its principles are a sound baseline: collect little, state the purpose, limit retention. Sharing between federal agencies falls under the Data Sharing Act 2025 (Act 864). The ministry's legal adviser should confirm the obligations.
- Show a privacy notice and offer correction and deletion. Add detection of names and addresses.
- *Already here:* messages containing a MyKad, phone, email or card number are stopped before the LLM and masked in the log.

## 5. AI-specific risks
- **Wrong answers:** keep the quote check, label answers as AI-generated, and have officers review a sample monthly.
- **Instructions hidden in a document or question:** treated as data in the prompts, and the LLM has no tools or database access. Test this before launch.
- **Oversight:** name an accountable owner and complete a risk assessment using the JDN public-sector AI guideline and the national AIGE guideline.

**Order of work:** hosting and LLM, sign-on and roles, audit logging, penetration test, then a pilot.
