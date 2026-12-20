[README.md](https://github.com/user-attachments/files/36615762/README.md)
# InvoiceFlow AI Pro — FastAPI Foundation (0.4)

**Invoice extraction, arithmetic validation, and human-in-the-loop review**, with a new authenticated REST API suitable for a portfolio demonstration.

## What is included?

- **Streamlit v0.3 retained**: manual text, PDF/image OCR, Groq structured extraction, editable review, audit JSON/CSV.
- **New FastAPI v0.4**: authenticated REST endpoints for one invoice per request.
- **Deterministic validation**: no LLM call for `POST /v1/validate`.
- **Documentation**: Swagger/OpenAPI at `/docs` and `/openapi.json`.
- **Offline tests**: no production Groq access needed for testing.
- **Docker**: `Dockerfile` builds the API image with Tesseract OCR installed.

### API routes

| Method | Path | Authentication | Purpose |
|---|---|---|---|
| GET | `/health` | Public | Health check; no secrets |
| POST | `/v1/validate` | `X-API-Key` | Validate invoice JSON arithmetic locally |
| POST | `/v1/extract/text` | `X-API-Key` | Extract one invoice from text with Groq |
| POST | `/v1/extract/file` | `X-API-Key` | Upload TXT/PDF/PNG/JPG/JPEG; OCR then Groq |

**Limits:** max upload 10 MiB, max 5 PDF pages, max 20 MP images, max extracted text 20,000 chars. Requests are not persisted in a database. API responses are drafts; neither OCR nor arithmetic validation guarantees invoice authenticity.

## Run locally

Python **3.11+** and system **Tesseract OCR** are required for scanned documents.

```bash
python -m venv .venv
# Activate .venv using your OS commands.
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and replace **both** placeholder secrets with your own values. Never commit `.env`.

```bash
uvicorn api_app:app --reload
```

- Swagger: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/health
- Click **Authorize** in Swagger, enter your `INVOICEFLOW_API_KEY`, and test `/v1/validate` first (no Groq calls).

### Sample `/v1/validate` request

```json
{
  "vendor": "PT Demo",
  "invoice_number": "INV-DEMO-01",
  "invoice_date": "2026-12-01",
  "currency": "IDR",
  "items": [
    {"description": "Buku", "quantity": 2, "unit_price": 25000, "line_total": 50000}
  ],
  "subtotal": 50000,
  "tax": 0,
  "shipping": 0,
  "discount": 0,
  "total": 50000
}
```

Expected validation status: `Aritmetika cocok`.

### Sample `/v1/extract/text` request

```json
{"text": "Invoice INV-DEMO-01. PT Demo. Buku 2 x 25000 = 50000. Subtotal 50000. Pajak 0, ongkir 0, diskon 0. Total 50000."}
```

This endpoint **calls Groq**, incurring API usage. Use only **synthetic invoices** in public demos.

### Keep using Streamlit

```bash
streamlit run streamlit_app.py
```

Streamlit Community Cloud may continue running the existing v0.3 UI. **It does not automatically expose the new FastAPI service**; start the API separately locally, in Docker, or on a suitable service.

## Docker (optional)

```bash
docker build -t invoiceflow-ai-pro .
docker run --rm -p 8000:8000 --env-file .env invoiceflow-ai-pro
```

Do not publicly expose the demo API without HTTPS, rate limits, better credential management, logging controls, and production security review. The shared API key is for a portfolio demonstration, **not user-account authentication**.

## Run tests

```bash
python -m pytest -q
```

GitHub Actions will run tests on pushes / PRs. The API tests replace real Groq calls with mocks.

## Architecture

```text
Client / Swagger / Automation
            |
        FastAPI api_app.py
            |
     +------+-------------------+
     |                          |
POST /validate            POST /extract
     |                          |
invoice_engine.py     text or document_reader.py (OCR)
     |                          |
     |                   invoice_engine.py (Groq)
     +-------------+------------+
                   |
          validate_invoice() [Python]
                   |
              JSON response

Streamlit UI (streamlit_app.py) still uses the same underlying modules.
```

## Next stages

- **0.5 — Batch processing**: multiple files, per-file status, bounded concurrency, export.
- **0.6 — PostgreSQL**: SQLAlchemy migrations, invoices/reviews tables, persisted status with isolated credentials.
- **0.7+ — Client readiness**: job queues, audit, authorization, rate limits, deployment, evaluation.

**Privacy:** For now use fake test data only. No permanent database and no automated payment decisions are provided.
