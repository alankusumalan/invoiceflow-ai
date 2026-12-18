"""Offline tests for human corrections, audit trail and final report."""
import copy

import pytest

from invoice_engine import build_report, validate_invoice
from review_engine import (
    ReviewError, build_reviewed_report, csv_safe_text, get_changes,
    normalize_review, parse_number,
)


@pytest.fixture
def original():
    return {
        'vendor': 'PT Nusantara Alat Kantor',
        'invoice_number': 'INV-2026-001',
        'invoice_date': '2026-12-01',
        'currency': 'IDR',
        'items': [
            {'description': 'Buku Catatan', 'quantity': 2, 'unit_price': 25000, 'line_total': 50000},
            {'description': 'Pulpen', 'quantity': 3, 'unit_price': 10000, 'line_total': 30000},
        ],
        'subtotal': 80000, 'tax': 8800, 'shipping': 0, 'discount': 0, 'total': 88800,
    }


def test_valid_review_preserves_math(original):
    final = normalize_review(original, original['items'])
    assert validate_invoice(final)['status'] == 'Aritmetika cocok'


def test_empty_values_not_silently_zeroed(original):
    data = copy.deepcopy(original)
    data['tax'] = ''
    cleaned = normalize_review(data, data['items'])
    assert cleaned['tax'] is None
    assert validate_invoice(cleaned)['status'] == 'Belum bisa diverifikasi penuh'


def test_detects_corrected_total(original):
    original['total'] = 99999
    draft = build_report(original, validate_invoice(original), {'source': 'TXT'})
    edited = copy.deepcopy(original)
    edited['total'] = 88800
    report = build_reviewed_report(draft, edited, 'Corrected based on demo document')
    assert report['validation']['status'] == 'Aritmetika cocok'
    assert report['review']['change_count'] == 1
    assert report['review']['changes'][0]['field'] == 'total'
    assert report['original_extraction']['total'] == 99999
    assert report['version'] == '0.3'


def test_change_item_quantity_shows_issue(original):
    draft = build_report(original, validate_invoice(original), {'source': 'TXT'})
    edited = copy.deepcopy(original)
    edited['items'][0]['quantity'] = 4
    report = build_reviewed_report(draft, edited)
    assert report['validation']['issues']
    assert report['review']['status'] == 'Reviewed — needs follow-up'
    assert any(c['field'] == 'items[1].quantity' for c in report['review']['changes'])


def test_removed_item_is_audited(original):
    revised = copy.deepcopy(original)
    revised['items'].pop()
    changes = get_changes(original, revised)
    assert any(c['field'] == 'items.length' for c in changes)
    assert any(c['field'] == 'items[2].description' for c in changes)


def test_added_item_is_audited(original):
    revised = copy.deepcopy(original)
    revised['items'].append({'description': 'Penggaris', 'quantity': 1, 'unit_price': 1000, 'line_total': 1000})
    changes = get_changes(original, revised)
    assert any(c['field'] == 'items.length' and c['after'] == 3 for c in changes)


def test_blank_new_row_ignored(original):
    rows = original['items'] + [{'description': '', 'quantity': None, 'unit_price': None, 'line_total': None}]
    assert len(normalize_review(original, rows)['items']) == 2


def test_row_missing_description_rejected(original):
    rows = original['items'] + [{'description': '', 'quantity': 1, 'unit_price': None, 'line_total': None}]
    with pytest.raises(ReviewError, match='deskripsi'):
        normalize_review(original, rows)


def test_negative_number_rejected():
    with pytest.raises(ReviewError, match='negatif'):
        parse_number('-10', 'harga')


def test_invalid_number_rejected():
    with pytest.raises(ReviewError, match='angka'):
        parse_number('not-a-number', 'pajak')


def test_ambiguous_thousand_format_rejected():
    with pytest.raises(ReviewError, match='pemisah ribuan'):
        parse_number('25,000', 'harga')


def test_nonfinite_numbers_rejected():
    with pytest.raises(ReviewError):
        parse_number(float('nan'), 'harga')
    with pytest.raises(ReviewError):
        parse_number(float('inf'), 'harga')


def test_3_decimal_places_rejected():
    with pytest.raises(ReviewError, match='dua angka'):
        parse_number('12.345', 'harga')


def test_none_and_zero_distinct():
    assert parse_number(None, 'pajak') is None
    assert parse_number('', 'pajak') is None
    assert parse_number('0', 'pajak') == 0


def test_currency_validation(original):
    data = copy.deepcopy(original)
    data['currency'] = 'rp'
    with pytest.raises(ReviewError, match='Mata uang'):
        normalize_review(data, data['items'])


def test_review_note_length(original):
    draft = build_report(original, validate_invoice(original), {'source': 'TXT'})
    with pytest.raises(ReviewError, match='Catatan'):
        build_reviewed_report(draft, original, 'A'*501)


def test_csv_injection_protection():
    assert csv_safe_text('=SUM(1,2)').startswith("'")
    assert csv_safe_text('  @cmd').startswith("'")
    assert csv_safe_text('Normal item') == 'Normal item'


def test_no_changing_original_data(original):
    source = copy.deepcopy(original)
    draft = build_report(original, validate_invoice(original), {'source': 'TXT'})
    edited = normalize_review(original, original['items'])
    _ = build_reviewed_report(draft, edited)
    assert original == source


def test_no_changes_audited(original):
    draft = build_report(original, validate_invoice(original), {'source': 'TXT'})
    report = build_reviewed_report(draft, original)
    assert report['review']['change_count'] == 0
    assert report['review']['status'] == 'Reviewed — arithmetic matches'


def test_too_many_rows_rejected(original):
    with pytest.raises(ReviewError, match='Maksimum'):
        normalize_review(original, original['items'] * 51)


def test_invalid_draft_rejected():
    with pytest.raises(ReviewError):
        build_reviewed_report({}, {})


def test_empty_nan_editor_row_ignored(original):
    rows = original['items'] + [{'description': None, 'quantity': float('nan'), 'unit_price': float('nan'), 'line_total': float('nan')}]
    assert len(normalize_review(original, rows)['items']) == 2
