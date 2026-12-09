"""InvoiceFlow AI v0.1 — text invoice extraction demo."""
import json
import os
import hmac
import streamlit as st
from invoice_engine import extract_invoice, validate_amounts

st.set_page_config(page_title="InvoiceFlow AI", page_icon="🧾", layout="wide")
st.title("🧾 InvoiceFlow AI")
st.caption("Intelligent Invoice Extraction & Validation • Versi 0.1")
st.info("Demo pembelajaran: gunakan invoice fiktif. Data dikirim ke penyedia API saat dianalisis. Belum mendukung PDF/gambar atau penyimpanan permanen.")


def secret(name):
    try:
        return st.secrets.get(name) or os.getenv(name, "")
    except Exception:
        return os.getenv(name, "")

api_key = secret("GROQ_API_KEY")
app_password = secret("APP_PASSWORD")
if not api_key or not app_password:
    st.error("Konfigurasi GROQ_API_KEY dan APP_PASSWORD di Streamlit Secrets terlebih dahulu.")
    st.stop()

pw = st.sidebar.text_input("Password Demo", type="password")
if not hmac.compare_digest(pw, app_password):
    st.warning("Masukkan password demo di sidebar untuk melanjutkan.")
    st.stop()

if "invoice_result" not in st.session_state:
    st.session_state.invoice_result = None

SAMPLE = """INVOICE (DEMO / DATA FIKTIF)
Vendor: PT Nusantara Alat Kantor
No. Invoice: INV-2026-001
Tanggal: 2026-12-01
Mata uang: IDR
1. Buku Catatan | qty: 2 | harga satuan: 25000 | jumlah: 50000
2. Pulpen | qty: 3 | harga satuan: 10000 | jumlah: 30000
Subtotal: 80000
PPN: 8800
Total: 88800
"""

with st.form("invoice_form"):
    invoice_text = st.text_area("Tempel teks invoice", value=SAMPLE, height=250,
                               help="Versi 0.1 hanya membaca teks yang ditempel.")
    submitted = st.form_submit_button("✨ Analisis Invoice", type="primary")

if submitted:
    st.session_state.invoice_result = None
    with st.spinner("AI sedang mengekstrak invoice..."):
        try:
            result = extract_invoice(invoice_text, api_key)
            checks = validate_amounts(result)
            st.session_state.invoice_result = {"invoice": result, "validation": checks}
            st.success("Ekstraksi selesai. Periksa kembali hasil AI dengan dokumen asli.")
        except Exception as exc:
            st.error(f"Analisis gagal ({type(exc).__name__}). Periksa Secrets, kuota API, atau format respons.")

if st.session_state.invoice_result:
    report = st.session_state.invoice_result
    data = report["invoice"]
    st.subheader("📋 Data Invoice")
    a, b, c = st.columns(3)
    a.metric("Vendor", data.get("vendor") or "Tidak ditemukan")
    b.metric("No. Invoice", data.get("invoice_number") or "Tidak ditemukan")
    c.metric("Tanggal", data.get("invoice_date") or "Tidak ditemukan")
    st.write("**Mata uang:**", data.get("currency") or "Tidak ditemukan")
    st.dataframe(data.get("items", []), use_container_width=True)
    st.write("**Subtotal:**", data.get("subtotal"))
    st.write("**Pajak:**", data.get("tax"))
    st.write("**Total:**", data.get("total"))
    st.subheader("🔍 Pemeriksaan Aritmetika")
    for check in report["validation"]:
        icon = "✅" if check["ok"] is True else "❌" if check["ok"] is False else "⚪"
        st.write(f"{icon} **{check['name']}** — {check['detail']}")
    st.caption("Pemeriksaan aritmetika bukan verifikasi keaslian invoice atau kecocokan dengan pesanan.")
    st.download_button("⬇️ Download Laporan JSON",
                       data=json.dumps(report, ensure_ascii=False, indent=2),
                       file_name="invoiceflow_report.json", mime="application/json")

st.divider()
st.caption("InvoiceFlow AI • Python • Streamlit • Groq • Human review required")
