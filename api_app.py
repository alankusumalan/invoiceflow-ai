"""InvoiceFlow AI Pro 0.4: small, authenticated FastAPI façade.

This API intentionally does not persist uploaded invoices. It exposes a single
invoice per request; batch processing will be implemented in version 0.5.
"""
from __future__ import annotations

import hmac
import os
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field

from document_reader import DocumentReadError, MAX_BYTES, read_document
from invoice_engine import (
    InvoiceExtractionError,
    build_report,
    extract_invoice,
    validate_invoice,
)

# Local development only: .env must never be committed to Git.
load_dotenv()

app = FastAPI(
    title="InvoiceFlow AI Pro API",
    version="0.4.0",
    description=(
        "Demo API for invoice extraction and arithmetic validation. "
        "Do not submit real confidential invoices. "
        "Invoice data is forwarded to Groq only when an extraction endpoint is called."
    ),
)

header_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(provided: Annotated[str | None, Depends(header_scheme)]) -> None:
    """Fail closed; a missing configured key never makes the API public."""
    expected = os.environ.get("INVOICEFLOW_API_KEY", "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="API access key belum dikonfigurasi.")
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="API key tidak valid.")


def require_groq_key() -> str:
    key = os.environ.get("GROQ_API_KEY", "").strip()
    if not key:
        raise HTTPException(status_code=503, detail="GROQ_API_KEY belum dikonfigurasi.")
    return key


class TextExtractionInput(BaseModel):
    text: str = Field(min_length=12, max_length=20_000)


class InvoiceItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(max_length=250)
    quantity: float | None = None
    unit_price: float | None = None
    line_total: float | None = None


class InvoiceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vendor: str | None = Field(default=None, max_length=250)
    invoice_number: str | None = Field(default=None, max_length=250)
    invoice_date: str | None = Field(default=None, max_length=60)
    currency: str | None = Field(default=None, max_length=10)
    items: list[InvoiceItemInput] = Field(default_factory=list, max_length=100)
    subtotal: float | None = None
    tax: float | None = None
    shipping: float | None = None
    discount: float | None = None
    total: float | None = None


def make_report(text: str, source: dict) -> dict:
    if not (12 <= len(text.strip()) <= 20_000):
        raise HTTPException(status_code=422, detail="Teks invoice harus 12–20.000 karakter.")
    try:
        invoice = extract_invoice(text, require_groq_key())
    except InvoiceExtractionError as exc:
        # Never disclose the upstream request, API token, or customer data.
        raise HTTPException(
            status_code=502,
            detail="Ekstraksi AI gagal. Periksa layanan Groq dan kuota API.",
        ) from exc
    validation = validate_invoice(invoice)
    report = build_report(invoice, validation, source)
    report["version"] = "pro-0.4"
    return report


@app.get("/health", tags=["System"])
def health() -> dict:
    """Public endpoint for availability checks; no secrets or customer data."""
    return {"status": "ok", "app": "InvoiceFlow AI Pro", "version": "0.4.0"}


@app.post("/v1/validate", tags=["Invoice"], dependencies=[Depends(require_api_key)])
def validate_only(invoice: InvoiceInput) -> dict:
    """Deterministic arithmetic checks without Groq or external network calls."""
    return {"validation": validate_invoice(invoice.model_dump())}


@app.post("/v1/extract/text", tags=["Invoice"], dependencies=[Depends(require_api_key)])
def extract_text(payload: TextExtractionInput) -> dict:
    """Analyze one synthetic invoice as text using Groq."""
    return make_report(payload.text, {"source": "Manual/API", "pages": 1, "ocr_pages": 0})


@app.post("/v1/extract/file", tags=["Invoice"], dependencies=[Depends(require_api_key)])
def extract_file(file: Annotated[UploadFile, File(description="TXT, PDF, PNG, JPG or JPEG, max 10 MB")]) -> dict:
    """Read one file with local OCR if necessary, then extract via Groq."""
    safe_name = Path((file.filename or "").replace("\\", "/")).name[:150]
    if not safe_name:
        raise HTTPException(status_code=422, detail="Nama file tidak valid.")
    if file.size is not None and file.size > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File terlalu besar (maksimum 10 MB).")
    content = file.file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="File terlalu besar (maksimum 10 MB).")
    try:
        text, metadata = read_document(safe_name, content)
    except DocumentReadError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return make_report(text, {"filename": safe_name, **metadata})
