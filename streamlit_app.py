"""InvoiceFlow AI v0.2 — upload OCR + LLM extraction + validation dashboard."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from pathlib import Path

import streamlit as st

from document_reader import DocumentReadError, read_document
from invoice_engine import InvoiceExtractionError, build_report, extract_invoice, format_money, validate_invoice

st.set_page_config(page_title='InvoiceFlow AI | Document Intelligence', page_icon='🧾', layout='wide')


def get_secret(name: str) -> str:
    try:
        value = st.secrets.get(name)
        if value:
            return str(value)
    except Exception:
        pass
    return os.environ.get(name, '')


api_key = get_secret('GROQ_API_KEY')
app_password = get_secret('APP_PASSWORD')

st.sidebar.title('🧾 InvoiceFlow AI')
st.sidebar.caption('Invoice Intelligence • Version 0.2')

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
        else:
            st.sidebar.error('Password salah.')
    st.title('🧾 InvoiceFlow AI')
    st.info('Masukkan password demo di sidebar untuk membuka aplikasi.')
    st.stop()

page = st.sidebar.radio('Menu', ['🔎 Invoice Analyzer', '📚 About & Limitations'])
if st.sidebar.button('Keluar'):
    for name in ('authenticated','report','ocr_text','ocr_meta'):
        st.session_state.pop(name, None)
    st.rerun()

if page == '📚 About & Limitations':
    st.title('📚 Tentang InvoiceFlow AI')
    st.write('InvoiceFlow AI v0.2 adalah demonstrasi Intelligent Document Processing menggunakan OCR lokal, Groq LLM, dan aturan validasi Python.')
    st.markdown('**Alur kerja:** TXT/PDF/Gambar → teks/OCR → Groq Structured Outputs → pemeriksaan aritmetika → JSON/CSV.')
    st.warning('Pakai **invoice fiktif** untuk demo. Teks dokumen dikirim ke API Groq ketika tombol Analisis ditekan. Tidak ada database yang menyimpan berkas, tetapi penyedia API memiliki kebijakan datanya sendiri.')
    st.info('Validasi aritmetika tidak memverifikasi keaslian invoice, identitas vendor, atau status pembayaran. Hasil OCR dan AI dapat keliru dan harus diperiksa manual.')
    st.caption('Batas: TXT/PDF/PNG/JPG/JPEG; maksimal 10 MB; maksimal 5 halaman PDF. PDF berbasis teks diproses tanpa OCR; scan memerlukan Tesseract.')
    st.stop()

st.title('🧾 InvoiceFlow AI — Document Analyzer')
st.caption('Upload invoice, ekstrak data dengan AI, lalu periksa total tagihan menggunakan Python.')

if not api_key:
    st.error('GROQ_API_KEY belum disetel di Streamlit Secrets.')
    st.stop()

mode = st.radio('Sumber invoice', ['🧪 Teks Demo / Manual', '📁 Upload PDF / Foto / TXT'], horizontal=True)
filename, invoice_text, meta = 'manual', '', {'source':'Manual','pages':1,'ocr_pages':0}

if mode.startswith('🧪'):
    demo_path = Path(__file__).parent / 'sample_data' / 'demo_invoice.txt'
    demo_text = demo_path.read_text(encoding='utf-8') if demo_path.exists() else ''
    invoice_text = st.text_area('Teks invoice', value=demo_text, height=265, help='Gunakan data fiktif. Data akan dikirim ke Groq saat dianalisis.')
else:
    upload = st.file_uploader('Upload PDF, PNG, JPG, JPEG atau TXT (maksimal 10 MB)', type=['pdf','png','jpg','jpeg','txt'])
    if upload is not None:
        filename = upload.name
        try:
            invoice_text, meta = read_document(upload.name, upload.getvalue())
            st.success(f'Teks terbaca: {len(invoice_text)} karakter | Sumber: {meta["source"]} | OCR: {meta["ocr_pages"]} halaman')
            with st.expander('Lihat teks hasil ekstraksi / OCR (periksa sebelum kirim ke AI)'):
                st.text_area('Teks sumber', invoice_text, height=240, disabled=True)
        except DocumentReadError as exc:
            st.error(str(exc))
            invoice_text = ''

st.warning('Gunakan invoice demo/fiktif. Jangan mengunggah dokumen finansial nyata atau informasi pribadi pada demo publik.')
# If the input changes, avoid displaying the report from an unrelated invoice.
source_fingerprint = hashlib.sha256((filename + '\n' + invoice_text).encode('utf-8')).hexdigest()
if st.session_state.get('source_fingerprint') != source_fingerprint:
    st.session_state.pop('report', None)
    st.session_state.source_fingerprint = source_fingerprint
if st.button('✨ Analisis Invoice', type='primary', disabled=not bool(invoice_text.strip())):
    # Clear stale results before a new attempt.
    st.session_state.pop('report', None)
    with st.spinner('Mengekstrak informasi invoice dengan Groq AI...'):
        try:
            invoice = extract_invoice(invoice_text, api_key)
            validation = validate_invoice(invoice)
            st.session_state.report = build_report(invoice, validation, {'filename':filename, **meta})
        except InvoiceExtractionError as exc:
            st.error(str(exc))

report = st.session_state.get('report')
if report:
    inv, val = report['invoice'], report['validation']
    st.divider()
    st.subheader('🔎 Hasil Ekstraksi')
    a,b,c = st.columns(3)
    a.metric('Vendor', inv.get('vendor') or 'Tidak tersedia')
    b.metric('Nomor invoice', inv.get('invoice_number') or 'Tidak tersedia')
    c.metric('Total tertera', format_money(inv.get('total'), inv.get('currency') or 'IDR'))
    st.write('**Tanggal:**', inv.get('invoice_date') or 'Tidak tersedia')
    st.write('**Mata uang:**', inv.get('currency') or 'Tidak tersedia')

    st.subheader('📦 Item Invoice')
    if inv.get('items'):
        rows = []
        for item in inv['items']:
            rows.append({
                'Deskripsi': item.get('description',''),
                'Jumlah': item.get('quantity'),
                'Harga satuan': item.get('unit_price'),
                'Total baris': item.get('line_total'),
            })
        st.dataframe(rows, use_container_width=True, hide_index=True)
    else:
        st.info('Tidak ada item yang berhasil diekstrak.')

    st.subheader('🧮 Pemeriksaan Aritmetika')
    if val['status'] == 'Aritmetika cocok':
        st.success('Aritmetika cocok menurut data yang diekstrak. Tetap lakukan verifikasi dokumen.')
    elif val['issues']:
        st.error(val['status'])
    else:
        st.warning(val['status'])
    for item in val['issues']:
        st.error('❌ ' + item)
    for item in val['warnings']:
        st.warning('⚠️ ' + item)

    x,y,z = st.columns(3)
    x.metric('Subtotal tertera', format_money(inv.get('subtotal'), inv.get('currency') or 'IDR'))
    y.metric('Pajak tertera', format_money(inv.get('tax'), inv.get('currency') or 'IDR'))
    z.metric('Total tertera', format_money(inv.get('total'), inv.get('currency') or 'IDR'))

    st.subheader('⬇️ Ekspor Laporan')
    st.download_button('Download JSON', json.dumps(report,ensure_ascii=False,indent=2), file_name='invoiceflow_report.json', mime='application/json')
    import csv
    from io import StringIO
    out = StringIO()
    writer = csv.DictWriter(out, fieldnames=['description','quantity','unit_price','line_total'])
    writer.writeheader()
    writer.writerows(inv.get('items', []))
    st.download_button('Download Item CSV', out.getvalue().encode('utf-8-sig'), file_name='invoiceflow_items.csv', mime='text/csv')
    with st.expander('Lihat JSON hasil AI'):
        st.json(inv)

st.divider()
st.caption('InvoiceFlow AI v0.2 | OCR + Structured Outputs + Python Validation | Educational demo')
