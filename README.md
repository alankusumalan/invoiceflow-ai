[README.md](https://github.com/user-attachments/files/36509204/README.md)
# 🧾 InvoiceFlow AI 0.2 — Invoice Document Intelligence

**Extract. Validate. Simplify.**

A portfolio demo that converts **typed invoice text, PDF documents, and images** into structured JSON, then checks invoice arithmetic with deterministic Python rules.

> Privacy: **Use fictional/synthetic invoice data.** The application performs OCR locally, then sends extracted text to Groq when the user clicks **Analyze**. No customer files are intentionally persisted. The prototype is not a payment authorization system.

## Features

- `.txt` text / `.pdf` files / `.png`, `.jpg`, `.jpeg` images
- PDF native-text extraction with PyMuPDF; Tesseract fallback for scanned pages
- Image OCR with Tesseract (English model; Indonesian invoice numbers usually work, but always inspect OCR)
- Groq LLM (`openai/gpt-oss-20b`) with strict structured JSON schema
- Vendor, invoice number, date, currency, line items, subtotal, tax, shipping, discount and total extraction
- Decimal-based line-item and total checks
- JSON report export and item CSV download
- Streamlit white/teal UI and password-protected demo access
- Automated Python tests using pytest

## Repository structure

```text
invoiceflow-ai/
├── streamlit_app.py          # Streamlit UI
├── invoice_engine.py        # Groq extraction and math checks
├── document_reader.py       # PDF/image/TXT parsing and OCR
├── requirements.txt         # Python packages
├── packages.txt             # Linux Tesseract dependencies
├── .streamlit/config.toml   # App theme
├── .gitignore
├── sample_data/
│   ├── demo_invoice.txt
│   ├── demo_invoice.pdf
│   └── demo_invoice.png
├── tests/
│   ├── test_invoice_engine.py
│   └── test_document_reader.py
└── .github/workflows/ci.yml # GitHub Actions
```

## Run locally

```bash
python -m venv .venv
# Activate the environment first
pip install -r requirements.txt
# Install the `tesseract` binary separately (Streamlit Cloud uses packages.txt)
streamlit run streamlit_app.py
```

Create local `.streamlit/secrets.toml` (NEVER commit this file):

```toml
GROQ_API_KEY = "your-groq-key"
APP_PASSWORD = "your-private-demo-password"
```

## Streamlit Community Cloud

Deploy your existing GitHub repository with main file `streamlit_app.py`. Put `GROQ_API_KEY` and `APP_PASSWORD` in **App settings → Secrets**. Put Tesseract Linux packages in `packages.txt`, not in `requirements.txt`.

## Tests

```bash
python -m pytest -q
```

These tests validate local extraction, mathematical verification, and mocked LLM responses. Real Groq calls must be tested with your own API key and quota.

## Demo examples

Upload `sample_data/demo_invoice.pdf` or `sample_data/demo_invoice.png`, or select the prefilled text. Expected vendor: **PT Nusantara Alat Kantor**, invoice number **INV-2026-001**, total **Rp88.800**. The sample uses fictitious tax values strictly for arithmetic demonstration.

## Limitations

- OCR can misread decimal separators or invoice quantities. Always inspect the extracted text and validate against the original document.
- Mathematical consistency does NOT authenticate an invoice, vendor, tax treatment, or payment status.
- No human-in-the-loop editing, batch upload, or persistent database yet; those are planned upgrades.
- 10MB/file, at most 5 PDF pages, 20MP image cap.
- Password demo is shared access, not multi-user authentication.

## Roadmap

- **0.2 (current):** OCR and PDF/photo uploads
- **0.3:** Human correction panel and audit log
- **0.4:** Batch processing and multi-invoice dashboard
- **0.5:** Structured extraction evaluation, CI and human-review metrics

## Tech stack

Python • Streamlit • Groq API • GPT-OSS 20B • PyMuPDF • Tesseract • Pillow • Pytest
