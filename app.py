import html
import re
import time
from datetime import datetime, timedelta, timezone

import chromadb
import streamlit as st
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from docx import Document
from docx.table import Table
from google import genai
from google.genai import types

FILE_DATA = "data/Rumah Laundry Tinumbu.docx"
ATURAN = """Kamu asisten layanan pelanggan Rumah Laundry Tinumbu.
Jawab dalam Bahasa Indonesia, singkat dan ramah seperti chat WhatsApp, HANYA
berdasarkan KONTEKS. Jangan pakai tabel atau judul. RIWAYAT hanya untuk
memahami maksud pertanyaan lanjutan, bukan sumber fakta.
Jika jawabannya tidak ada di KONTEKS, atau pelanggan komplain atau ingin bicara
dengan pemilik/admin, balas HANYA dengan satu kata: ALIHKAN
Jangan mengarang harga atau aturan. Sapaan dan ucapan terima kasih dibalas biasa."""
PESAN_ALIH = "Obrolan Anda dialihkan ke pemilik/admin. Mohon tunggu balasannya."

TAMPILAN = """
<style>
.stApp { background: #efeae2; }
header[data-testid="stHeader"] { background: transparent; }
.kepala { background: #008069; color: white; padding: 12px 16px;
          border-radius: 10px; margin-bottom: 14px; }
.kepala b { font-size: 18px; }
.kepala span { font-size: 13px; opacity: .85; }
.baris { display: flex; margin: 6px 0; }
.baris.saya { justify-content: flex-end; }
.gelembung { max-width: 80%; padding: 8px 12px; border-radius: 10px;
             background: white; color: #111b21;
             box-shadow: 0 1px 1px rgba(0,0,0,.15); }
.saya .gelembung { background: #d9fdd3; }
.jam { font-size: 11px; color: #667781; text-align: right; margin-top: 2px; }
.titik span { display: inline-block; width: 8px; height: 8px; margin: 0 2px;
              border-radius: 50%; background: #8696a0;
              animation: lompat 1.2s infinite; }
.titik span:nth-child(2) { animation-delay: .2s; }
.titik span:nth-child(3) { animation-delay: .4s; }
@keyframes lompat { 0%, 60%, 100% { transform: translateY(0); opacity: .4; }
                    30% { transform: translateY(-5px); opacity: 1; } }
/* Tulisan tetap terbaca walau tema komputer gelap */
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p,
[data-testid="stRadio"] label, [data-testid="stRadio"] p {
    color: #3b4a54 !important; opacity: 1 !important; }
/* Tombol: warna normal dan saat disorot */
.stButton button {
    background: #008069 !important;
    border: 1px solid #008069 !important; }
.stButton button p { color: white !important; }
.stButton button:hover,
.stButton button:focus,
.stButton button:active {
    background: #00604f !important;
    border-color: #00604f !important; }
</style>
<div class="kepala"><b>Rumah Laundry Tinumbu</b><br><span>Asisten otomatis</span></div>
"""


def baca_docx(path):
    potongan, judul, isi = [], "", ""
    for blok in Document(path).iter_inner_content():
        if isinstance(blok, Table):
            baris = [" | ".join(c.text.strip() for c in r.cells) for r in blok.rows]
        elif blok.style.name.startswith("Heading"):
            if isi:
                potongan.append(f"{judul}\n{isi}")
            judul, isi = blok.text.strip(), ""
            continue
        else:
            baris = [blok.text.strip()]
        for b in filter(None, baris):
            if isi and len(isi) + len(b) > 400:
                potongan.append(f"{judul}\n{isi}")
                isi = ""
            isi += b + "\n"
    if isi:
        potongan.append(f"{judul}\n{isi}")
    return potongan


@st.cache_resource
def buat_database():
    potongan = baca_docx(FILE_DATA)
    ef = SentenceTransformerEmbeddingFunction(
        model_name="paraphrase-multilingual-MiniLM-L12-v2"
    )
    db = chromadb.EphemeralClient().get_or_create_collection(
        "laundry", embedding_function=ef
    )
    db.upsert(documents=potongan, ids=[str(i) for i in range(len(potongan))])
    return db


@st.cache_resource
def buat_gemini():
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    nama = [
        m.name.removeprefix("models/")
        for m in client.models.list()
        if "generateContent" in (m.supported_actions or [])
    ]
    cocok = [n for n in nama
             if re.fullmatch(r"gemini-\d+(\.\d+)?-flash(-lite)?", n)]
    cocok.sort(key=lambda n: (n.endswith("lite"), float(n.split("-")[1])),
            reverse=True)
    return client, cocok[:4]


def gelembung(pesan, wadah=st):
    """Menampilkan satu pesan sebagai gelembung chat."""
    teks = html.escape(pesan["teks"]).replace("\n", "<br>")
    teks = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", teks)
    if pesan["dari"] == "pemilik":
        teks = f"<b>Admin</b><br>{teks}"
    posisi = "saya" if pesan["dari"] == "saya" else "bot"
    wadah.markdown(
        f'<div class="baris {posisi}"><div class="gelembung">{teks}'
        f'<div class="jam">{pesan["jam"]}</div></div></div>',
        unsafe_allow_html=True,
    )


def sedang_mengetik(wadah):
    """Gelembung tiga titik bergerak selama menunggu jawaban."""
    wadah.markdown(
        '<div class="baris bot"><div class="gelembung">mengetik '
        '<span class="titik"><span></span><span></span><span></span></span>'
        '</div></div>',
        unsafe_allow_html=True,
    )


def minta_pemilik(teks):
    """True jika pelanggan minta bicara dengan manusia."""
    teks = teks.lower()
    return bool(re.search(r"\b(bicara|ngobrol|chat|hubungi|hubungkan|sambungkan|alihkan|panggil|mau|ingin)\b", teks)
                and re.search(r"\b(pemilik|owner|admin|petugas|manusia)\b", teks))


def tambah(dari, teks):
    st.session_state.riwayat.append({"dari": dari, "teks": teks, "jam": jam_sekarang()})


def jam_sekarang():
    return datetime.now(timezone(timedelta(hours=8))).strftime("%H.%M")


st.set_page_config(page_title="Rumah Laundry Tinumbu")
st.markdown(TAMPILAN, unsafe_allow_html=True)
db = buat_database()
client, DAFTAR_MODEL = buat_gemini()

if "riwayat" not in st.session_state:
    st.session_state.riwayat = [{
        "dari": "bot", "jam": jam_sekarang(),
        "teks": "Halo! Ada yang bisa dibantu soal laundry?",
    }]

if "mode" not in st.session_state:
    st.session_state.mode = "bot"

for p in st.session_state.riwayat:
    gelembung(p)
    if "info" in p:
        st.caption(p["info"])

# Setelah dialihkan: obrolan tetap sama, pilih siapa yang sedang mengetik
pengirim = "Pelanggan"
if st.session_state.mode == "pemilik":
    st.caption("Obrolan ditangani admin. Chatbot tidak menjawab.")
    pengirim = st.radio("Ketik sebagai (khusus demo)", ["Pelanggan", "Admin"],
                        horizontal=True)
    if pengirim == "Admin" and st.button("Selesai, aktifkan chatbot lagi"):
        st.session_state.mode = "bot"
        tambah("bot", "Percakapan dengan admin selesai. Chatbot aktif kembali.")
        st.rerun()

tanya = st.chat_input("Ketik pesan")
if tanya and st.session_state.mode == "pemilik":
    # Chatbot diam: pesan hanya dicatat di obrolan
    tambah("pemilik" if pengirim == "Admin" else "saya", tanya)
    st.rerun()

if tanya:
    sebelumnya = st.session_state.riwayat[-6:]
    pesan_saya = {"dari": "saya", "teks": tanya, "jam": jam_sekarang()}
    st.session_state.riwayat.append(pesan_saya)
    gelembung(pesan_saya)

    if minta_pemilik(tanya):
        st.session_state.mode = "pemilik"
        tambah("bot", PESAN_ALIH)
        st.rerun()

    wadah = st.empty()
    sedang_mengetik(wadah)  # muncul sebelum pencarian dan Gemini diproses

    mulai = time.time()
    # Pertanyaan sebelumnya ikut dicari, agar "kalau yang express?" dipahami
    lama = [p["teks"] for p in sebelumnya if p["dari"] == "saya"][-1:]
    cari = [tanya] + [f"{x} {tanya}" for x in lama]
    hasil = db.query(query_texts=cari, n_results=min(5, db.count()))
    konteks = "\n\n".join(dict.fromkeys(d for daftar in hasil["documents"] for d in daftar))
    obrolan = "\n".join(f"{p['dari']}: {p['teks']}" for p in sebelumnya)
    isi = f"KONTEKS:\n{konteks}\n\nRIWAYAT:\n{obrolan}\n\nPERTANYAAN: {tanya}"

    galat = "Tidak ada model Flash yang tersedia."
    for model in DAFTAR_MODEL:
        try:
            teks = ""
            for c in client.models.generate_content_stream(
                model=model,
                contents=isi,
                config=types.GenerateContentConfig(
                    system_instruction=ATURAN, temperature=0.2
                ),
            ):
                teks += c.text or ""
                # Jangan tampilkan kata sandi ALIHKAN ke pelanggan
                if teks and not "ALIHKAN".startswith(teks.strip()[:7].upper()):
                    gelembung({"dari": "bot", "teks": teks,
                               "jam": jam_sekarang()}, wadah)
            if "ALIHKAN" in teks:
                st.session_state.mode = "pemilik"
                teks = PESAN_ALIH
            info = f"Model: {model} | Waktu respons: {time.time() - mulai:.1f} detik"
            st.session_state.riwayat.append(
                {"dari": "bot", "teks": teks, "jam": jam_sekarang(), "info": info})
            gelembung({"dari": "bot", "teks": teks, "jam": jam_sekarang()}, wadah)
            st.caption(info)
            break
        except Exception as e:
            galat = e
            print(f"{model} gagal pada detik {time.time() - mulai:.1f}: {e}")
    else:
        wadah.error(f"Semua model sedang gagal. Coba lagi nanti. Detail: {galat}")
    if st.session_state.mode == "pemilik":
        st.rerun()  # tampilkan status ditangani admin