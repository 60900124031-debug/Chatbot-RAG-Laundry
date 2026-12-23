> **Tugas Besar (Tubes) Mata Kuliah Kecerdasan Buatan (MK55)** > Program Studi Sistem Informasi, Fakultas Sains dan Teknologi, > UIN Alauddin Makassar

# Chatbot Layanan Pelanggan Rumah Laundry Tinumbu

Chatbot berbasis Retrieval-Augmented Generation (RAG) yang menjawab pertanyaan
pelanggan tentang harga, peraturan, SOP, antar-jemput, dan jam operasional.
Proyek akhir mata kuliah Kecerdasan Buatan.

## Fitur
- Jawaban berdasarkan dokumen layanan laundry
- Tampilan percakapan bergaya WhatsApp (belum terhubung ke WhatsApp asli)
- Riwayat chat selama sesi berlangsung
- Indikator mengetik
- Pengalihan ke admin jika diminta atau jawaban tidak tersedia
- Model cadangan jika model utama gagal

## Teknologi
- Python 3.11 dan Streamlit
- Google Gemini API (Flash-Lite, cadangan Flash)
- Sentence-Transformers: paraphrase-multilingual-MiniLM-L12-v2
- ChromaDB
- python-docx

## Struktur Folder
```
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
└── data/
    └── Rumah Laundry Tinumbu.docx
```

## Cara Menjalankan
1. Clone repositori
   ```
   git clone https://github.com/60900124031-debug/Chatbot-RAG-Laundry
   cd Chatbot-RAG-Laundry
   ```
2. Pasang pustaka
   ```
   python -m pip install -r requirements.txt
   ```
3. Buat file `.streamlit/secrets.toml`
   ```
   GEMINI_API_KEY = "isi-api-key-anda"
   ```
4. Jalankan
   ```
   python -m streamlit run app.py
   ```

## Keterbatasan
- Memerlukan koneksi internet dan bergantung pada kuota Gemini API
- Riwayat chat hilang saat halaman dimuat ulang
- Balasan admin hanya simulasi pada layar yang sama

## Tim
- Nama Anggota 1 (NIM)
- Nama Anggota 2 (NIM)
