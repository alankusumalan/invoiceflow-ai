# InvoiceFlow AI Pro 0.4 — Upgrade guide

Upgrade the existing `invoiceflow-ai` GitHub repository; **do not create a new repo**. Back up any custom modifications before replacing files. This release is based on the InvoiceFlow AI 0.3 project snapshot prepared earlier; the live repository was not directly accessible for verification.

## Replace whole files

- `requirements.txt`
- `.gitignore`
- `README.md`
- `.github/workflows/ci.yml`

## Create new files

- `api_app.py`
- `tests/test_api_app.py`
- `.env.example` (safe placeholder values, no real secrets)
- `Dockerfile`
- `.dockerignore`
- `UPGRADE_PRO_04.md` (this guide)

## Keep unchanged

- `streamlit_app.py`, `invoice_engine.py`, `document_reader.py`, `review_engine.py`
- other pre-existing tests, `.streamlit/config.toml`, `packages.txt`, and sample_data.

## Run

1. Upload changed/new files to GitHub.
2. Check GitHub Actions. Test calls are mocked, so no Groq secret required for CI.
3. Download/clone the repository to a local computer with Python 3.11+.
4. Run `pip install -r requirements.txt`.
5. Create your private `.env` using `.env.example`.
6. Run `uvicorn api_app:app --reload` and open `http://127.0.0.1:8000/docs`.
7. Click **Authorize**, enter `INVOICEFLOW_API_KEY`, and run the validation endpoint.
8. Try text extraction with your Groq test key using a **fictional invoice**.

Tesseract is required only for image/scanned-PDF OCR. `packages.txt` remains for Streamlit deployment; the `Dockerfile` installs Tesseract for the API container.

**The Streamlit deployment does not host FastAPI by itself.** Do not make the API public with a shared test key or with confidential invoices.
