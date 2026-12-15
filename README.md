# Sistem Media Monitoring & Analisis Sentimen Berita AI - Komdigi

Sistem otomatisasi pemantauan berita publik, ringkasan otomatis, klasifikasi topik, dan deteksi urgensi isu berbasis AI untuk kebutuhan Kementerian Komunikasi dan Digital (Komdigi).

## Arsitektur & Teknologi
- **Backend:** Python, FastAPI, Uvicorn
- **Data Collection:** RSS Feed (`feedparser`), `requests`, `BeautifulSoup4`
- **AI Engine:** Google Gemini API (`gemini-3.5-flash-lite`) dengan *Structured JSON Output* (`Pydantic`)
- **Database:** SQLite (dengan deduplikasi URL otomatis)
- **Scheduler:** APScheduler (penarikan otomatis setiap 2 jam)
- **Frontend:** HTML, Tailwind CSS, Chart.js

## Cara Menjalankan di Lokal
1. Aktifkan virtual environment: `venv\Scripts\activate`
2. Install dependensi: `pip install -r requirements.txt`
3. Buat file `.env` dan isi `GEMINI_API_KEY=api_key_kamu`
4. Jalankan server: `uvicorn main:app --reload`
5. Buka dashboard di `http://127.0.0.1:8000`