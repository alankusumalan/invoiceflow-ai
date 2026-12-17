import pytest

from document_reader import DocumentReadError, read_document


def test_valid_txt():
    text, metadata = read_document('invoice.txt', b'Invoice No 1234 and Total 89000')
    assert 'Invoice No' in text
    assert metadata['ocr_pages'] == 0


def test_invalid_extension():
    with pytest.raises(DocumentReadError):
        read_document('evil.exe', b'not an invoice')


def test_empty_file():
    with pytest.raises(DocumentReadError):
        read_document('invoice.txt', b'')


def test_reject_oversized_file():
    with pytest.raises(DocumentReadError):
        read_document('invoice.txt', b'X' * (10 * 1024 * 1024 + 1))


def test_pdf_text_extraction():
    import pymupdf
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((70, 80), 'Invoice No 12345 | Vendor Example | Total IDR 89000')
    data = pdf.tobytes()
    pdf.close()
    text, metadata = read_document('invoice.pdf', data)
    assert 'Invoice No 12345' in text
    assert metadata['pages'] == 1
    assert metadata['ocr_pages'] == 0


def test_pdf_page_limit():
    import pymupdf
    pdf = pymupdf.open()
    for _ in range(6):
        pdf.new_page()
    data = pdf.tobytes()
    pdf.close()
    with pytest.raises(DocumentReadError, match='Maksimum 5'):
        read_document('invoice.pdf', data)


def test_bad_image():
    with pytest.raises(DocumentReadError):
        read_document('bad.png', b'not a real image')


def test_scanned_pdf_ocr():
    from pathlib import Path
    import pymupdf
    png = Path(__file__).parents[1] / 'sample_data' / 'demo_invoice.png'
    image_doc = pymupdf.open(stream=png.read_bytes(), filetype='png')
    data = image_doc.convert_to_pdf()
    image_doc.close()
    text, meta = read_document('scan.pdf', data)
    assert 'INV-2026-001' in text
    assert meta['ocr_pages'] == 1
