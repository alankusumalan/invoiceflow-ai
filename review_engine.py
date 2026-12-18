"""Human-in-the-loop invoice review; deterministic checks and audit trail.

No API calls, database, automatic payment approvals, or persistent files.
All financial values in output are JSON numbers for the portfolio demo.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import math
from typing import Any

from invoice_engine import validate_invoice

HEADER_TEXT_FIELDS = ('vendor', 'invoice_number', 'invoice_date', 'currency')
HEADER_MONEY_FIELDS = ('subtotal', 'tax', 'shipping', 'discount', 'total')
ITEM_FIELDS = ('description', 'quantity', 'unit_price', 'line_total')
MAX_ITEMS = 100
MAX_AMOUNT = Decimal('100000000000000')


class ReviewError(ValueError):
    """An edited value needs correction before the review can be saved."""


def parse_number(value: Any, label: str) -> float | None:
    """Parse a numeric field; blanks stay unknown rather than becoming zero.

    Input must use plain numerals: 25000 or 25000.50, not 25.000 to mean 25,000.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise ReviewError(f'{label}: gunakan angka, bukan true/false.')
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
        if ',' in value or ' ' in value:
            raise ReviewError(f'{label}: gunakan angka tanpa pemisah ribuan, contoh 25000 atau 25000.50.')
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ReviewError(f'{label}: nilai harus berupa angka atau dikosongkan.') from exc
    if not number.is_finite() or abs(number) > MAX_AMOUNT:
        raise ReviewError(f'{label}: angka tidak valid atau terlalu besar.')
    if number < 0:
        raise ReviewError(f'{label}: angka tidak boleh negatif.')
    # Never round user edits without disclosure: support up to two decimal places.
    if number.as_tuple().exponent < -2 and number != number.quantize(Decimal('0.01')):
        raise ReviewError(f'{label}: maksimal dua angka di belakang koma.')
    return float(number)


def _empty_editor_cell(value: Any) -> bool:
    # Streamlit/pandas may represent an empty number cell as floating-point NaN.
    return (value is None or (isinstance(value, str) and not value.strip())
            or (isinstance(value, float) and math.isnan(value)))


def normalize_review(header: dict, items: list[dict]) -> dict:
    """Build an invoice payload from the edited Streamlit form and data editor."""
    if not isinstance(header, dict) or not isinstance(items, list):
        raise ReviewError('Format data koreksi tidak valid.')
    if len(items) > MAX_ITEMS:
        raise ReviewError(f'Maksimum {MAX_ITEMS} baris item per invoice.')
    result: dict = {}
    for field in HEADER_TEXT_FIELDS:
        value = header.get(field)
        cleaned = str(value).strip() if value is not None else ''
        if len(cleaned) > 250:
            raise ReviewError(f'{field}: teks maksimal 250 karakter.')
        result[field] = cleaned or None
    if result['currency']:
        currency = result['currency'].upper()
        if len(currency) != 3 or not currency.isalpha() or not currency.isascii():
            raise ReviewError('Mata uang harus 3 huruf, misalnya IDR atau USD.')
        result['currency'] = currency
    for field in HEADER_MONEY_FIELDS:
        result[field] = parse_number(header.get(field), field)

    clean_items = []
    for idx, row in enumerate(items, 1):
        if not isinstance(row, dict):
            raise ReviewError(f'Baris {idx}: data item tidak valid.')
        description = str(row.get('description') or '').strip()
        # Empty rows added through st.data_editor are ignored.
        numeric_is_blank = all(
            _empty_editor_cell(row.get(key))
            for key in ('quantity', 'unit_price', 'line_total')
        )
        if not description and numeric_is_blank:
            continue
        if not description:
            raise ReviewError(f'Baris {idx}: deskripsi item tidak boleh kosong.')
        if len(description) > 250:
            raise ReviewError(f'Baris {idx}: deskripsi maksimal 250 karakter.')
        clean_items.append({
            'description': description,
            'quantity': parse_number(None if _empty_editor_cell(row.get('quantity')) else row.get('quantity'), f'Baris {idx}, qty'),
            'unit_price': parse_number(None if _empty_editor_cell(row.get('unit_price')) else row.get('unit_price'), f'Baris {idx}, harga satuan'),
            'line_total': parse_number(None if _empty_editor_cell(row.get('line_total')) else row.get('line_total'), f'Baris {idx}, total baris'),
        })
    result['items'] = clean_items
    return result


def get_changes(original: dict, revised: dict) -> list[dict]:
    """Represent every visible field alteration, including removed/added rows."""
    changes: list[dict] = []
    for key in HEADER_TEXT_FIELDS + HEADER_MONEY_FIELDS:
        before, after = original.get(key), revised.get(key)
        if before != after:
            changes.append({'field': key, 'before': before, 'after': after})
    old_items = original.get('items') or []
    new_items = revised.get('items') or []
    if len(old_items) != len(new_items):
        changes.append({'field': 'items.length', 'before': len(old_items), 'after': len(new_items)})
    for idx in range(max(len(old_items), len(new_items))):
        before_row = old_items[idx] if idx < len(old_items) else {}
        after_row = new_items[idx] if idx < len(new_items) else {}
        for key in ITEM_FIELDS:
            before, after = before_row.get(key), after_row.get(key)
            if before != after:
                changes.append({'field': f'items[{idx + 1}].{key}', 'before': before, 'after': after})
    return changes


def build_reviewed_report(draft_report: dict, revised_invoice: dict, reviewer_note: str = '') -> dict:
    """User-confirmed report with deterministic revalidation and audit of edits."""
    if not isinstance(draft_report, dict) or not isinstance(draft_report.get('invoice'), dict):
        raise ReviewError('Hasil ekstraksi awal belum tersedia.')
    if not isinstance(revised_invoice, dict):
        raise ReviewError('Data hasil koreksi tidak valid.')
    note = reviewer_note.strip()
    if len(note) > 500:
        raise ReviewError('Catatan review maksimal 500 karakter.')
    # Normalize even when called outside Streamlit.
    final_invoice = normalize_review(revised_invoice, revised_invoice.get('items', []))
    validation = validate_invoice(final_invoice)
    changes = get_changes(draft_report['invoice'], final_invoice)
    status = ('Reviewed — arithmetic matches' if validation['status'] == 'Aritmetika cocok'
              else 'Reviewed — needs follow-up')
    return {
        'app': 'InvoiceFlow AI',
        'version': '0.3',
        'note': 'Ditinjau manusia; pemeriksaan aritmetika tidak membuktikan invoice sah.',
        'source': draft_report.get('source', {}),
        'original_extraction': draft_report['invoice'],
        'invoice': final_invoice,
        'validation': validation,
        'review': {
            'status': status,
            'reviewed_at_utc': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'change_count': len(changes),
            'changes': changes,
            'reviewer_note': note,
        },
    }


def csv_safe_text(value: Any) -> str:
    """Prevent spreadsheet formula injection in downloaded item CSV files."""
    text = '' if value is None else str(value)
    if text.lstrip().startswith(('=', '+', '-', '@', '\t', '\r', '\n')) or text.startswith(('\t', '\r', '\n')):
        return "'" + text
    return text
