# InvoiceFlow AI v0.2 → v0.3 — GitHub Upgrade Guide

Repository: `alankusumalan/invoiceflow-ai`. **Do not create a new repository.**

This upgrade is based on the complete v0.2 starter package from this conversation. It has **not been verified against the user's latest GitHub commit**; keep a backup of any personal changes.

## Replace the WHOLE content of these existing files

| GitHub path | Action |
|---|---|
| `streamlit_app.py` | **REPLACE FULL FILE** |
| `README.md` | **REPLACE FULL FILE** |
| `UPGRADE_GUIDE.md` | **REPLACE FULL FILE**, if it exists; otherwise create it |

## Create these files

| GitHub path | Action |
|---|---|
| `review_engine.py` | **CREATE NEW FILE** |
| `tests/test_review_engine.py` | **CREATE NEW FILE** |

## Do not touch these files (if they match v0.2)

- `invoice_engine.py`
- `document_reader.py`
- `requirements.txt`
- `packages.txt`
- `tests/test_invoice_engine.py`
- `tests/test_document_reader.py`
- `sample_data/` example files
- `.github/workflows/ci.yml`
- `.streamlit/config.toml`
- `.gitignore`

## Upload directions

1. Download `invoiceflow-ai-v03-upgrade.zip`, then extract it.
2. For **REPLACE**, open the matching file in GitHub, click the pencil icon, select ALL current code, paste the full corresponding code from the ZIP, and **Commit changes**.
3. For **CREATE**, click **Add file → Create new file**, type the exact path in the table, paste all code from the matching file in the ZIP, then **Commit changes**.
4. Keep both `GROQ_API_KEY` and `APP_PASSWORD` in **Streamlit Community Cloud Secrets**. No new key or package is necessary.
5. Open the Streamlit app and test the manual demo invoice, then the PDF/image demo, then the human review tab.
6. Open GitHub → Actions → InvoiceFlow AI - Unit Tests and confirm the workflow is successful. Tests are not verified on GitHub until the remote job finishes.

## Expected new behavior

- After Groq AI extraction, three tabs appear: Original AI Result, Edit & Confirm, Audit & Download.
- Change a number and save: Python revalidates the arithmetic, keeping the original AI result in the reviewed JSON.
- Final exports appear ONLY after a review is saved.

**Reminder:** This is a fictional-data educational demo and does not authorize invoices or move money.
