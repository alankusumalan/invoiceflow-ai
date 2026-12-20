"""Offline FastAPI tests; Groq is replaced by a deterministic test double."""
from __future__ import annotations

from copy import deepcopy

from fastapi.testclient import TestClient
import pytest

import api_app

client = TestClient(api_app.app)
HEADERS = {"X-API-Key": "sample-testing-key-do-not-use-in-production"}


@pytest.fixture(autouse=True)
def test_environment(monkeypatch):
    monkeypatch.setenv("INVOICEFLOW_API_KEY", HEADERS["X-API-Key"])
    monkeypatch.setenv("GROQ_API_KEY", "mock-groq-key")


@pytest.fixture
def demo_invoice():
    return {
        "vendor": "PT Demo",
        "invoice_number": "INV-DEMO-01",
        "invoice_date": "2026-12-01",
        "currency": "IDR",
        "items": [{
            "description": "Buku", "quantity": 2, "unit_price": 25000,
            "line_total": 50000,
        }],
        "subtotal": 50000,
        "tax": 0,
        "shipping": 0,
        "discount": 0,
        "total": 50000,
    }


def test_health_is_public():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert "GROQ_API_KEY" not in str(res.json())


def test_api_key_is_required(demo_invoice):
    res = client.post("/v1/validate", json=demo_invoice)
    assert res.status_code == 401


def test_wrong_key_is_rejected(demo_invoice):
    res = client.post("/v1/validate", json=demo_invoice, headers={"X-API-Key": "wrong"})
    assert res.status_code == 401


def test_missing_config_fails_closed(monkeypatch, demo_invoice):
    monkeypatch.delenv("INVOICEFLOW_API_KEY")
    res = client.post("/v1/validate", json=demo_invoice, headers=HEADERS)
    assert res.status_code == 503


def test_valid_invoice_arithmetic(demo_invoice):
    res = client.post("/v1/validate", json=demo_invoice, headers=HEADERS)
    assert res.status_code == 200
    assert res.json()["validation"]["status"] == "Aritmetika cocok"


def test_mismatch_invoice_flagged(demo_invoice):
    data = deepcopy(demo_invoice)
    data["total"] = 99000
    res = client.post("/v1/validate", json=data, headers=HEADERS)
    assert res.status_code == 200
    assert res.json()["validation"]["issues"]


def test_text_extraction_with_mock(monkeypatch, demo_invoice):
    def fake_extract(text, api_key):
        assert "INV-DEMO-01" in text
        assert api_key == "mock-groq-key"
        return deepcopy(demo_invoice)

    monkeypatch.setattr(api_app, "extract_invoice", fake_extract)
    res = client.post(
        "/v1/extract/text",
        headers=HEADERS,
        json={"text": "Invoice INV-DEMO-01 atas nama PT Demo sejumlah 50000"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["invoice"]["vendor"] == "PT Demo"
    assert res.json()["validation"]["status"] == "Aritmetika cocok"
    assert res.json()["version"] == "pro-0.4"


def test_missing_groq_key(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    res = client.post("/v1/extract/text", json={"text": "A valid text invoice of sufficient length"}, headers=HEADERS)
    assert res.status_code == 503


def test_short_text_is_rejected():
    res = client.post("/v1/extract/text", json={"text": "short"}, headers=HEADERS)
    assert res.status_code == 422


def test_file_upload_with_mock(monkeypatch, demo_invoice):
    monkeypatch.setattr(api_app, "extract_invoice", lambda text, key: deepcopy(demo_invoice))
    res = client.post(
        "/v1/extract/file", headers=HEADERS,
        files={"file": ("invoice.txt", b"Invoice test data for our demo INV-DEMO-01", "text/plain")},
    )
    assert res.status_code == 200, res.text
    assert res.json()["source"]["filename"] == "invoice.txt"
    assert res.json()["invoice"]["invoice_number"] == "INV-DEMO-01"


def test_reject_unsupported_upload():
    res = client.post(
        "/v1/extract/file", headers=HEADERS,
        files={"file": ("malware.exe", b"not a supported invoice", "application/octet-stream")},
    )
    assert res.status_code == 422


def test_reject_oversized_upload():
    res = client.post(
        "/v1/extract/file", headers=HEADERS,
        files={"file": ("oversized.txt", b"x" * (10 * 1024 * 1024 + 1), "text/plain")},
    )
    assert res.status_code == 413


def test_provider_error_redacted(monkeypatch):
    def fail_extract(text, key):
        raise api_app.InvoiceExtractionError("private customer content must not leak")
    monkeypatch.setattr(api_app, "extract_invoice", fail_extract)
    res = client.post(
        "/v1/extract/text", json={"text": "valid invoice data content longer than twelve characters"}, headers=HEADERS
    )
    assert res.status_code == 502
    assert "private" not in res.text


def test_openapi_has_auth_scheme():
    res = client.get("/openapi.json")
    assert res.status_code == 200
    schema = res.json()
    assert "APIKeyHeader" in schema["components"]["securitySchemes"]
