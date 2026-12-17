from types import SimpleNamespace

import pytest

from invoice_engine import (
    InvoiceExtractionError, build_report, extract_invoice, format_money,
    validate_invoice,
)


@pytest.fixture
def good_invoice():
    return {
        'vendor': 'PT Nusantara Alat Kantor',
        'invoice_number': 'INV-2026-001',
        'invoice_date': '2026-12-01',
        'currency': 'IDR',
        'items': [
            {'description':'Buku Catatan','quantity':2,'unit_price':25000,'line_total':50000},
            {'description':'Pulpen','quantity':3,'unit_price':10000,'line_total':30000},
        ],
        'subtotal':80000, 'tax':8800, 'shipping':0, 'discount':0, 'total':88800,
    }


def test_valid_invoice(good_invoice):
    result = validate_invoice(good_invoice)
    assert result['status'] == 'Aritmetika cocok'
    assert result['issues'] == []
    assert result['computed_subtotal'] == 80000


def test_wrong_total_detected(good_invoice):
    good_invoice['total'] = 99999
    result = validate_invoice(good_invoice)
    assert 'Tidak cocok' in result['status']
    assert any('Total ' in issue for issue in result['issues'])


def test_wrong_line_detected(good_invoice):
    good_invoice['items'][0]['line_total'] = 45000
    assert any('Baris 1' in issue for issue in validate_invoice(good_invoice)['issues'])


def test_missing_tax_is_incomplete(good_invoice):
    good_invoice['tax'] = None
    report = validate_invoice(good_invoice)
    assert report['status'] == 'Belum bisa diverifikasi penuh'
    assert report['warnings']


def test_vendor_missing_needs_review(good_invoice):
    good_invoice['vendor'] = None
    assert validate_invoice(good_invoice)['warnings']


def test_negative_discount_flagged(good_invoice):
    good_invoice['discount'] = -1000
    assert validate_invoice(good_invoice)['issues']


def test_format_money():
    assert format_money(88800) == 'Rp88.800'
    assert format_money(None) == 'Tidak tersedia'
    assert format_money(1234.5) == 'Rp1.234,50'


def test_invoice_without_items_is_incomplete(good_invoice):
    good_invoice['items'] = []
    assert validate_invoice(good_invoice)['status'] != 'Aritmetika cocok'


def test_mock_groq_extraction(good_invoice):
    import json
    class Chat:
        def create(self, **kwargs):
            assert kwargs['model'] == 'openai/gpt-oss-20b'
            assert kwargs['response_format']['json_schema']['strict'] is True
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(good_invoice)))])
    client = SimpleNamespace(chat=SimpleNamespace(completions=Chat()))
    result = extract_invoice('Dokumen invoice test yang valid.', 'test-key', client=client)
    assert result['invoice_number'] == good_invoice['invoice_number']


def test_short_text_rejected():
    with pytest.raises(InvoiceExtractionError):
        extract_invoice('abc', 'key')


def test_report_has_version(good_invoice):
    report = build_report(good_invoice, validate_invoice(good_invoice), {'source': 'TXT'})
    assert report['version'] == '0.2'
