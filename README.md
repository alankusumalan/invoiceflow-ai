[README.md](https://github.com/user-attachments/files/36554551/README.md)
# 🧾 InvoiceFlow AI 0.3 — Human-in-the-Loop Invoice Intelligence

**Extract. Review. Validate.**

Portfolio prototype that reads fictional invoices from **TXT, PDF, scanned PDF, or JPG/PNG**, extracts structured invoice fields with **Groq GPT-OSS**, and lets a person **correct the extracted data before exporting a reviewed report**.

This project demonstrates a real engineering separation: OCR/document parsing, LLM extraction, deterministic numeric validation, and a human-review workflow with an auditable diff.

## What's new in 0.3

- **Editable invoice header:** vendor, invoice number, date, currency, subtotal, tax, shipping, discount, total.
- **Editable line items:** add, remove, or correct descriptions, quantities, prices, and line totals with Streamlit's `st.data_editor`.
- **Revalidation after review:** rerun the existing `validate_invoice()` arithmetic rules without a second API request.
- **Change audit:** record the values that differ between AI extraction and the reviewed invoice, with UTC review time and optional reviewer notes.
- **Reviewed JSON + line-item CSV + audit CSV:** exports are enabled only after pressing **Save Corrections & Revalidate**.
- **Safer numeric handling:** missing fields stay `null`, invalid/negative amounts are blocked, maximum two decimal places, and CSV text is protected from spreadsheet formula injection.
- **41 local unit tests** (22 human-review tests and 19 existing extraction/OCR tests).

## Processing pipeline

```text
TXT / PDF / JPEG / PNG  ──> document_reader.py (PyMuPDF / Tesseract)
                                       │
                                       ▼
                         Groq structured JSON extraction
                             (invoice_engine.py)
                                       │
                                       ▼
                     Original AI result + arithmetic check
                                       │
                                       ▼
                        HUMAN EDIT + REVIEW CONFIRMATION
                                (review_engine.py)
                                       │
                                       ▼
                       Deterministic Python revalidation
                                       │
                                       ▼
                           Reviewed JSON / CSV + audit
```

## Files

| File | Responsibility |
|---|---|
| `streamlit_app.py` | Demo login, upload, AI extraction, editable review UI, exports |
| `document_reader.py` | Text extraction and OCR for PDF/image/TXT |
| `invoice_engine.py` | Groq JSON-schema extraction and invoice arithmetic validation |
| `review_engine.py` | Normalize edits, track changes, build reviewed reports |
| `tests/test_review_engine.py` | Unit tests for changes, precision, missing values, errors, CSV safety |
| `tests/test_invoice_engine.py` | Original validation and mocked Groq tests |
| `tests/test_document_reader.py` | Original document parsing tests |
| `sample_data/` | Fictional sample invoice in TXT, PDF, PNG |
| `.github/workflows/ci.yml` | Automated unit tests via GitHub Actions |

## Run locally

```bash
python -m venv .venv
# Activate the environment first.
python -m pip install -r requirements.txt
# Install the system Tesseract OCR executable separately.
streamlit run streamlit_app.py
```

Create a **local-only** `.streamlit/secrets.toml` (do NOT commit):

```toml
GROQ_API_KEY = "your-groq-api-key"
APP_PASSWORD = "a-private-demo-password"
```

For **Streamlit Community Cloud**, use your existing `invoiceflow-ai` repository, main file `streamlit_app.py`, and set both values in **App settings → Secrets**. `packages.txt` installs Linux OCR dependencies.

## First demo test

1. Login with your password.
2. Choose **Demo / Manual Text** or upload `sample_data/demo_invoice.pdf` / `.png`.
3. Press **Analyze with Groq AI**.
4. Open **Corrections & Confirmation**. Verify vendor, invoice number, items, tax, and total against the fictional source.
5. To see the audit work, deliberately change **Total** from `88800` to `90000`, then click **Save Corrections & Revalidate**.
6. The app should flag an **arithmetic mismatch** and record `total` as changed.
7. Correct it back to `88800`, save again, and download the **Reviewed JSON**, **Item CSV**, and **Audit CSV**.

Example fictional invoice:

| Field | Value |
|---|---|
| Vendor | PT Nusantara Alat Kantor |
| Invoice number | INV-2026-001 |
| Two note books | 2 × Rp25,000 |
| Pens | 3 × Rp10,000 |
| Subtotal | Rp80,000 |
| Tax (fictional example) | Rp8,800 |
| Shipping / discount | 0 |
| Total | Rp88,800 |

## Tests

```bash
python -m pytest -q
python -m compileall -q streamlit_app.py review_engine.py invoice_engine.py document_reader.py
```

Tests use fake invoice data and mocked LLM output. They **do not** prove the production website, real Groq API call, or OCR accuracy on arbitrary scanned invoices.

## Security & limitations

- **Use fictional invoices only.** OCR is performed locally in the Streamlit app, but the resulting text is sent to Groq when the user clicks Analyze.
- Raw documents are not intentionally written to disk; extracted data and review changes are kept in session memory and lost when the session ends.
- Reviewed JSON contains both the **original AI extraction** and **corrected values**. Protect exported data.
- The demo login is one shared password, **not** role-based authentication, a persistent audit system, or a real approval workflow.
- Validation checks numeric consistency only. It **does not** prove document authenticity, supplier identity, tax compliance, or payment status.
- User changes are recorded as a **difference against the original AI extraction**, not a complete immutable sequence of every edit.
- OCR is fallible; default Tesseract language is English (`eng`). PDF input is limited to 5 pages, 10 MB, and 20 MP for images.
- Numbers must be entered without thousand separators, e.g., `25000`; `25000.50` is permitted. Empty means unknown; `0` means explicit zero.
- Tesseract scanning in a public demo can be compute-intensive; upload restrictions do not fully mitigate untrusted-file risk.

## Roadmap

- **0.1** — Invoice text extraction + Python arithmetic validation
- **0.2** — PDF/image upload and local Tesseract OCR
- **0.3** — Editable corrections, human confirmation, revalidation, review audit exports
- **0.4** — Multi-invoice batch processing with a per-document work queue
- **0.5** — Evaluation dataset, field-level extraction accuracy, and operational metrics

**Tech stack:** Python • Streamlit • PyMuPDF • Tesseract OCR • Groq GPT-OSS • JSON Schema • Decimal • Pytest • GitHub Actions
