"""InvoiceFlow AI 0.3: document OCR, AI extraction, human review and audit export.

Demonstration only: use synthetic invoices. Reports stay in Streamlit session state.
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import json
import os
from io import StringIO
from pathlib import Path

import streamlit as st

from document_reader import DocumentReadError, read_document
from invoice_engine import InvoiceExtractionError, build_report, extract_invoice, format_money
from review_engine import ReviewError, build_reviewed_report, csv_safe_text, normalize_review

st.set_page_config(page_title='InvoiceFlow AI | Human Review', page_icon='🧾', layout='wide')


def get_secret(name: str) -> str:
    try:
        value = st.secrets.get(name)
        if value:
            return str(value)
    except Exception:
        pass
    return os.environ.get(name, '')


def export_items_csv(items: list[dict]) -> bytes:
    output = StringIO()
    fields = ['description', 'quantity', 'unit_price', 'line_total']
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction='ignore')
    writer.writeheader()
    for item in items:
        writer.writerow({key: csv_safe_text(item.get(key)) if key == 'description'
                         else item.get(key) for key in fields})
    return output.getvalue().encode('utf-8-sig')


def export_audit_csv(changes: list[dict]) -> bytes:
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=['field', 'before', 'after'])
    writer.writeheader()
    for entry in changes:
        writer.writerow({
            'field': csv_safe_text(entry['field']),
            'before': csv_safe_text(entry['before']),
            'after': csv_safe_text(entry['after']),
        })
    return output.getvalue().encode('utf-8-sig')


def show_validation(validation: dict) -> None:
    status = validation['status']
    if status == 'Aritmetika cocok':
        st.success('Perhitungan sesuai berdasarkan angka yang tersedia. Ini BUKAN bukti keaslian invoice.')
    elif validation['issues']:
        st.error(status)
    else:
        st.warning(status)
    for issue in validation['issues']:
        st.error('❌ ' + issue)
    for warning in validation['warnings']:
        st.warning('⚠️ ' + warning)


api_key = get_secret('GROQ_API_KEY')
app_password = get_secret('APP_PASSWORD')
st.sidebar.title('🧾 InvoiceFlow AI')
st.sidebar.caption('Document Intelligence • Version 0.3')

if not app_password:
    st.error('APP_PASSWORD belum disetel di Streamlit Secrets.')
    st.stop()

if not st.session_state.get('authenticated', False):
    with st.sidebar.form('login_form'):
        entered = st.text_input('Password Demo', type='password')
        login = st.form_submit_button('Masuk', use_container_width=True)
    if login:
        if hmac.compare_digest(entered, app_password):
            st.session_state.authenticated = True
            st.rerun()
        st.sidebar.error('Password salah.')
    st.title('🧾 InvoiceFlow AI')
    st.info('Masukkan password demo pada sidebar.')
    st.stop()

page = st.sidebar.radio('Menu', ['🔎 Invoice Analyzer & Review', '📚 About & Limitations'])
if st.sidebar.button('Keluar'):
    for key in ('authenticated', 'draft_report', 'reviewed_report', 'source_fingerprint',
                'upload_cache', 'extract_generation'):
        st.session_state.pop(key, None)
    st.rerun()

if page == '📚 About & Limitations':
    st.title('📚 Tentang InvoiceFlow AI 0.3')
    st.write('Aplikasi portofolio yang menggabungkan OCR lokal, Groq Structured Outputs, '
             'perbaikan oleh manusia, dan validasi aritmetika Python.')
    st.markdown('**Alur:** TXT/PDF/Foto → OCR → Groq → Edit item & nominal → Validasi ulang → Audit JSON/CSV.')
    st.warning('Gunakan dokumen fiktif. Teks OCR dikirim ke Groq hanya saat pengguna menekan Analisis. '
               'Koreksi tidak mengirim permintaan AI baru.')
    st.info('Riwayat koreksi disimpan hanya selama sesi Streamlit. Tidak ada database permanen atau '
            'akun individu. Password demo adalah pembatas akses bersama, bukan autentikasi produksi.')
    st.error('Perhitungan yang cocok bukan bukti invoice asli, vendor valid, atau pembayaran selesai.')
    st.caption('Batas input: TXT/PDF/PNG/JPG/JPEG; maksimum 10 MB; PDF maksimum 5 halaman; gambar maksimum 20 MP.')
    st.stop()

st.title('🧾 InvoiceFlow AI — Human Review Studio')
st.caption('Versi 0.3 • Ekstraksi dokumen → perbaikan manusia → validasi ulang → laporan dengan audit perubahan.')
st.warning('Gunakan invoice fiktif. Jangan memasukkan invoice perusahaan, identitas pribadi, atau data finansial rahasia ke demo publik.')

mode = st.radio('Sumber invoice', ['🧪 Demo / Teks Manual', '📁 Upload PDF / Foto / TXT'], horizontal=True)
filename, invoice_text, meta = 'manual', '', {'source': 'Manual', 'pages': 1, 'ocr_pages': 0}

if mode.startswith('🧪'):
    demo_path = Path(__file__).parent / 'sample_data' / 'demo_invoice.txt'
    demo_text = demo_path.read_text(encoding='utf-8') if demo_path.exists() else ''
    invoice_text = st.text_area('Teks invoice', value=demo_text, height=230)
    fingerprint = hashlib.sha256(('manual\n' + invoice_text).encode('utf-8')).hexdigest()
else:
    upload = st.file_uploader('Pilih dokumen (maksimal 10 MB)', type=['txt','pdf','png','jpg','jpeg'])
    if upload is not None:
        filename = upload.name
        content = upload.getvalue()
        fingerprint = hashlib.sha256(b'upload\x00' + filename.encode('utf-8') + b'\x00' + content).hexdigest()
        cache = st.session_state.get('upload_cache')
        if cache and cache.get('fingerprint') == fingerprint:
            invoice_text, meta = cache['text'], cache['meta']
        else:
            try:
                invoice_text, meta = read_document(filename, content)
                st.session_state.upload_cache = {
                    'fingerprint': fingerprint, 'text': invoice_text, 'meta': meta
                }
            except DocumentReadError as exc:
                st.error(str(exc))
                invoice_text = ''
        if invoice_text:
            st.success(f'Teks terbaca: {len(invoice_text)} karakter | {meta["source"]} | OCR: {meta["ocr_pages"]} halaman')
            with st.expander('Periksa teks OCR sebelum dikirim ke AI'):
                st.text_area('Hasil OCR', invoice_text, height=230, disabled=True)
    else:
        fingerprint = 'no-upload'
        st.info('Unggah dokumen fiktif untuk memulai.')

# Never show a result from a different document.
if st.session_state.get('source_fingerprint') != fingerprint:
    st.session_state.source_fingerprint = fingerprint
    st.session_state.pop('draft_report', None)
    st.session_state.pop('reviewed_report', None)
    st.session_state.extract_generation = 0

if st.button('✨ Analisis dengan Groq AI', type='primary', disabled=not bool(invoice_text.strip())):
    st.session_state.pop('draft_report', None)
    st.session_state.pop('reviewed_report', None)
    if not api_key:
        st.error('GROQ_API_KEY belum dikonfigurasi di Streamlit Secrets.')
    else:
        with st.spinner('Mengekstrak informasi invoice...'):
            try:
                invoice = extract_invoice(invoice_text, api_key)
                from invoice_engine import validate_invoice
                draft = build_report(invoice, validate_invoice(invoice), {'filename': filename, **meta})
                draft['version'] = '0.3'
                st.session_state.draft_report = draft
                st.session_state.extract_generation += 1
                st.success('Ekstraksi AI selesai. Sekarang tinjau dan konfirmasi hasilnya.')
            except InvoiceExtractionError as exc:
                st.error(str(exc))

draft = st.session_state.get('draft_report')
if not draft:
    st.info('Mulai dengan menekan **Analisis dengan Groq AI**, lalu lakukan koreksi di tab kedua.')
    st.stop()

st.divider()
st.subheader('Hasil analisis & koreksi')
tab_ai, tab_review, tab_export = st.tabs(['1. Hasil AI', '2. Koreksi & Konfirmasi', '3. Audit & Download'])

with tab_ai:
    invoice = draft['invoice']
    c1, c2, c3 = st.columns(3)
    c1.metric('Vendor', invoice.get('vendor') or 'Tidak tersedia')
    c2.metric('Nomor invoice', invoice.get('invoice_number') or 'Tidak tersedia')
    c3.metric('Total tertera', format_money(invoice.get('total'), invoice.get('currency') or 'IDR'))
    st.write('**Tanggal:**', invoice.get('invoice_date') or 'Tidak tersedia')
    st.write('**Mata uang:**', invoice.get('currency') or 'Tidak tersedia')
    st.dataframe(invoice.get('items', []), hide_index=True, use_container_width=True)
    st.subheader('Validasi awal')
    show_validation(draft['validation'])
    st.caption('Ini hasil AI, belum dikoreksi manusia. Jangan menganggapnya laporan final.')

with tab_review:
    st.write('**Langkah 1:** Edit informasi yang salah. **Langkah 2:** Klik Simpan Koreksi & Validasi Ulang.')
    st.caption('Kolom angka menggunakan format tanpa pemisah ribuan: tulis 25000, bukan 25.000. '
               'Jika angka tidak tercantum, biarkan kosong, bukan 0.')

    reviewed = st.session_state.get('reviewed_report')
    starting = reviewed['invoice'] if reviewed else draft['invoice']
    revision_key = f'{fingerprint[:12]}_{st.session_state.extract_generation}'
    with st.form(f'form_review_{revision_key}'):
        a, b = st.columns(2)
        with a:
            vendor = st.text_input('Nama vendor', value=starting.get('vendor') or '')
            invoice_number = st.text_input('Nomor invoice', value=starting.get('invoice_number') or '')
        with b:
            invoice_date = st.text_input('Tanggal invoice', value=starting.get('invoice_date') or '', help='Tulis tanggal sesuai sumber, misalnya 2026-12-01')
            currency = st.text_input('Mata uang (3 huruf)', value=starting.get('currency') or '')
        st.write('**Perincian item (bisa menambah atau menghapus baris)**')
        edited_items = st.data_editor(
            starting.get('items', []),
            num_rows='dynamic',
            use_container_width=True,
            hide_index=True,
            key=f'editable_items_{revision_key}',
            column_config={
                'description': st.column_config.TextColumn('Deskripsi', required=False),
                'quantity': st.column_config.NumberColumn('Jumlah', min_value=0.0, step=1.0),
                'unit_price': st.column_config.NumberColumn('Harga satuan', min_value=0.0, step=1.0),
                'line_total': st.column_config.NumberColumn('Total baris', min_value=0.0, step=1.0),
            },
        )
        col1, col2, col3 = st.columns(3)
        with col1:
            subtotal = st.text_input('Subtotal', value='' if starting.get('subtotal') is None else str(starting['subtotal']))
            tax = st.text_input('Pajak', value='' if starting.get('tax') is None else str(starting['tax']))
        with col2:
            shipping = st.text_input('Ongkir', value='' if starting.get('shipping') is None else str(starting['shipping']))
            discount = st.text_input('Diskon', value='' if starting.get('discount') is None else str(starting['discount']))
        with col3:
            total = st.text_input('Total tertera', value='' if starting.get('total') is None else str(starting['total']))
        review_note = st.text_area('Catatan pemeriksaan (opsional)', max_chars=500, help='Contoh: harga item kedua dikoreksi berdasarkan PDF demo.')
        submit_review = st.form_submit_button('✅ Simpan Koreksi & Validasi Ulang', type='primary')

    if submit_review:
        try:
            if hasattr(edited_items, 'to_dict'):
                editable_rows = edited_items.to_dict(orient='records')
            else:
                editable_rows = list(edited_items)
            header = {
                'vendor': vendor, 'invoice_number': invoice_number,
                'invoice_date': invoice_date, 'currency': currency,
                'subtotal': subtotal, 'tax': tax,
                'shipping': shipping, 'discount': discount, 'total': total,
            }
            corrected = normalize_review(header, editable_rows)
            confirmed = build_reviewed_report(draft, corrected, review_note)
            st.session_state.reviewed_report = confirmed
            st.success('Koreksi tercatat dan angka divalidasi ulang. Lihat hasil di tab Audit & Download.')
            show_validation(confirmed['validation'])
        except ReviewError as exc:
            st.error(f'Koreksi belum bisa disimpan: {exc}')

with tab_export:
    report = st.session_state.get('reviewed_report')
    if not report:
        st.info('Belum ada hasil review. Isi form pada tab Koreksi & Konfirmasi dan klik Simpan.')
    else:
        review = report['review']
        st.subheader('Hasil review manusia')
        st.write('**Status:**', review['status'])
        st.write('**Waktu review (UTC):**', review['reviewed_at_utc'])
        st.metric('Jumlah perubahan dari hasil AI', review['change_count'])
        show_validation(report['validation'])
        st.write('**Total akhir:**', format_money(report['invoice'].get('total'), report['invoice'].get('currency') or 'IDR'))
        if review['changes']:
            st.dataframe(review['changes'], hide_index=True, use_container_width=True)
        else:
            st.caption('Tidak ada nilai yang diubah; pengguna tetap meninjau dan mengonfirmasi.')
        st.info('Review manusia dan kesesuaian aritmetika tidak memverifikasi keaslian invoice.')
        st.download_button('⬇️ Download Reviewed JSON',
                           json.dumps(report, ensure_ascii=False, indent=2),
                           file_name='invoiceflow_reviewed_report.json', mime='application/json')
        st.download_button('⬇️ Download Item CSV', export_items_csv(report['invoice']['items']),
                           file_name='invoiceflow_reviewed_items.csv', mime='text/csv')
        st.download_button('⬇️ Download Audit CSV', export_audit_csv(review['changes']),
                           file_name='invoiceflow_review_audit.csv', mime='text/csv')

st.divider()
st.caption('InvoiceFlow AI 0.3 | Local OCR + Groq + Human Review + Deterministic Validation | Demo data only')
