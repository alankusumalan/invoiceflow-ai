# InvoiceFlow AI — Intelligent Invoice Extraction & Validation

A portfolio demo that extracts structured fields from **pasted invoice text**, then verifies the arithmetic independently in Python.

## Version 0.1 features
- Groq LLM (`openai/gpt-oss-20b`) with JSON-schema structured outputs.
- Vendor, invoice number, date, currency, items, subtotal, tax, total.
- Independent `Decimal` arithmetic checks, with pass/fail/unknown results.
- Streamlit interface and JSON report download.
- Fictional example invoice and unit tests.

**Limitations:** This version does not OCR images or parse PDF files. Amounts may be misread by AI. Review results before use. No invoice authenticity verification or automatic accounting actions. No permanent storage. Use only synthetic invoice data for this demo; API requests transmit text to Groq.

## Run locally

```bash
pip install -r requirements.txt
mkdir -p .streamlit
# Create .streamlit/secrets.toml (never commit):
# GROQ_API_KEY = "your_key"
# APP_PASSWORD = "your_password"
streamlit run streamlit_app.py
```

## Unit tests

```bash
python -m unittest discover -s tests -v
```

## Streamlit Community Cloud

- GitHub repository: `invoiceflow-ai`
- Main file: `streamlit_app.py`
- Configure `GROQ_API_KEY` and `APP_PASSWORD` in app Secrets.

## Roadmap
- v0.2: PDF text extraction, image OCR (with consent and size limits).
- v0.3: Manual edits and CSV export.
- v0.4: Batch processing and database.
- v0.5: evaluation dataset, CI, and observability.
