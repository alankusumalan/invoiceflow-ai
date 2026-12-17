"""Local text extraction from TXT, PDFs, and images (no remote OCR service)."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 5
MAX_IMAGE_PIXELS = 20_000_000
ALLOWED_EXTENSIONS = {'.txt', '.pdf', '.png', '.jpg', '.jpeg'}


class DocumentReadError(ValueError):
    """Raised for unreadable, unsupported, or oversized documents."""


def _ocr(image) -> str:
    try:
        import pytesseract
        from PIL import ImageOps
        if image.width * image.height > MAX_IMAGE_PIXELS:
            raise DocumentReadError('Resolusi gambar terlalu besar (maksimum 20 MP).')
        image = ImageOps.autocontrast(ImageOps.exif_transpose(image).convert('L'))
        text = pytesseract.image_to_string(image, lang='eng', config='--psm 6').strip()
        return text
    except DocumentReadError:
        raise
    except (ImportError, OSError) as exc:
        raise DocumentReadError('OCR belum tersedia. Periksa packages.txt dan requirements.txt.') from exc
    except Exception as exc:
        if 'tesseract' in str(exc).lower():
            raise DocumentReadError('Tesseract OCR tidak ditemukan. Pastikan packages.txt sudah diterapkan.') from exc
        raise DocumentReadError('OCR gambar gagal. Coba gambar lain yang lebih jelas.') from exc


def read_document(filename: str, content: bytes) -> tuple[str, dict]:
    """Return (extracted text, metadata) from one small supported document."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentReadError('Format tidak didukung. Gunakan TXT, PDF, PNG, JPG atau JPEG.')
    if not content:
        raise DocumentReadError('File kosong.')
    if len(content) > MAX_BYTES:
        raise DocumentReadError('File terlalu besar. Maksimum 10 MB.')

    if ext == '.txt':
        try:
            text = content.decode('utf-8-sig').strip()
        except UnicodeDecodeError as exc:
            raise DocumentReadError('TXT harus berformat UTF-8.') from exc
        meta = {'source': 'TXT', 'pages': 1, 'ocr_pages': 0}

    elif ext in {'.png', '.jpg', '.jpeg'}:
        from PIL import Image, UnidentifiedImageError
        try:
            Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
            with Image.open(BytesIO(content)) as image:
                image.load()
                text = _ocr(image)
        except DocumentReadError:
            raise
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise DocumentReadError('Gambar tidak dapat dibaca.') from exc
        meta = {'source': 'Image OCR', 'pages': 1, 'ocr_pages': 1}

    else:
        import pymupdf
        try:
            doc = pymupdf.open(stream=content, filetype='pdf')
        except Exception as exc:
            raise DocumentReadError('PDF tidak valid atau rusak.') from exc
        try:
            if doc.needs_pass:
                raise DocumentReadError('PDF dilindungi password. Gunakan PDF tanpa password.')
            if doc.page_count > MAX_PAGES:
                raise DocumentReadError(f'Maksimum {MAX_PAGES} halaman PDF per analisis.')
            parts, ocr_pages = [], 0
            for page in doc:
                page_text = page.get_text('text', sort=True).strip()
                # OCR scanned (or nearly empty) pages, not all pages unnecessarily.
                if len(page_text) < 35:
                    from PIL import Image
                    dpi = 160
                    predicted_pixels = page.rect.width * page.rect.height * (dpi / 72.0) ** 2
                    if predicted_pixels > MAX_IMAGE_PIXELS:
                        raise DocumentReadError('Halaman PDF terlalu besar untuk OCR (maksimal 20 MP).')
                    pix = page.get_pixmap(dpi=dpi, alpha=False)
                    with Image.open(BytesIO(pix.tobytes('png'))) as image:
                        text_ocr = _ocr(image)
                    if len(text_ocr) > len(page_text):
                        page_text = text_ocr
                    ocr_pages += 1
                if page_text:
                    parts.append(f'[Halaman {page.number + 1}]\n{page_text}')
            text = '\n\n'.join(parts).strip()
            meta = {'source': 'PDF', 'pages': doc.page_count, 'ocr_pages': ocr_pages}
        finally:
            doc.close()

    if len(text.strip()) < 12:
        raise DocumentReadError('Teks tidak terbaca. Coba foto yang lebih jelas atau tempel teks manual.')
    return text[:20_000], meta
