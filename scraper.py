import os
import time
import json
import feedparser
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from database import init_db, cek_berita_ada, simpan_berita

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

class AnalisisBerita(BaseModel):
    ringkasan: str = Field(description="Ringkasan inti berita dalam 2-3 kalimat padat.")
    sentimen: str = Field(description="Label sentimen: hanya pilih 'Positif', 'Negatif', atau 'Netral'.")
    kategori: str = Field(description="Kategori topik, misal: 'Infrastruktur Digital', 'Keamanan Siber', 'Regulasi & Kebijakan', 'Hoaks/Disinformasi', atau 'Umum'.")
    urgensi: str = Field(description="Tingkat urgensi isu untuk dipantau Komdigi: 'Rendah', 'Sedang', atau 'Tinggi'.")

def ambil_isi_berita(url: str) -> str:
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(response.content, 'html.parser')
        paragraf = soup.find_all('p')
        teks_bersih = " ".join([p.get_text().strip() for p in paragraf if len(p.get_text().strip()) > 30])
        return teks_bersih[:3000]
    except Exception:
        return ""

def analisis_dengan_gemini(judul: str, isi: str) -> dict:
    prompt = f"""
    Anda adalah analis media untuk Kementerian Komunikasi dan Digital (Komdigi).
    Analisis berita berikut berdasarkan sudut pandang dampaknya terhadap kebijakan publik, reputasi instansi, dan ekosistem digital Indonesia.
    
    Judul: {judul}
    Isi Berita: {isi}
    """
    try:
        response = client.models.generate_content(
            model='gemini-3.5-flash-lite',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=AnalisisBerita,
                temperature=0.2,
            ),
        )
        return json.loads(response.text)
    except Exception as e:
        print(f"Error Gemini API: {e}")
        return None

def jalankan_pipeline(rss_url: str = "https://news.google.com/rss/search?q=Komdigi&hl=id&gl=ID&ceid=ID:id", batas_berita: int = 5):
    init_db()
    print(f"[{time.strftime('%H:%M:%S')}] Mengambil feed berita...")
    
    try:
        resp = requests.get(rss_url, headers=HEADERS, timeout=15)
        feed = feedparser.parse(resp.content)
    except Exception as e:
        print(f"Gagal mengakses RSS feed: {e}")
        return 0

    berita_baru = 0
    for entry in feed.entries[:batas_berita]:
        link = entry.link
        judul = entry.title
        
        # Cek deduplikasi: lewati jika sudah ada di SQLite
        if cek_berita_ada(link):
            print(f"[SKIP - Sudah di DB] {judul[:60]}...")
            continue
            
        tanggal = entry.get("published", "Tidak diketahui")
        print(f"[BARU] Memproses: {judul[:60]}...")
        
        isi = ambil_isi_berita(link)
        if len(isi) < 100:
            isi = BeautifulSoup(entry.get("summary", judul), "html.parser").get_text()

        hasil_ai = analisis_dengan_gemini(judul, isi)
        if hasil_ai:
            data_tersimpan = {
                "judul": judul,
                "tanggal": tanggal,
                "link": link,
                **hasil_ai
            }
            simpan_berita(data_tersimpan)
            berita_baru += 1
            print(f"   -> Tersimpan! ({hasil_ai['sentimen']} | Urgensi: {hasil_ai['urgensi']})")
        
        time.sleep(5)  # Jeda rate limit Free Tier

    print(f"Selesai. {berita_baru} berita baru ditambahkan ke database.\n")
    return berita_baru

if __name__ == "__main__":
    jalankan_pipeline(batas_berita=5)