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

MODEL_VERSION = "gemini-3.5-flash-lite"
AMBANG_CONFIDENCE = 0.75  # Ambang penerimaan otomatis; di bawah ini masuk 'Perlu Ditinjau'

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

class AnalisisBerita(BaseModel):
    ringkasan: str = Field(description="Ringkasan inti berita dalam 2-3 kalimat padat dengan mempertahankan konteks negasi penting.")
    sentimen: str = Field(description="Label sentimen terhadap kinerja/reputasi Komdigi atau ekosistem digital: pilih 'Positif', 'Negatif', atau 'Netral'. Jangan gunakan Netral jika berita ambigu/campuran; turunkan skor confidence saja.")
    kategori: str = Field(description="Kategori topik: 'Infrastruktur Digital', 'Keamanan Siber', 'Regulasi & Kebijakan', 'Hoaks/Disinformasi', atau 'Umum'.")
    urgensi: str = Field(description="Tingkat urgensi isu untuk dipantau Komdigi: 'Rendah', 'Sedang', atau 'Tinggi'.")
    confidence: float = Field(description="Skor keyakinan klasifikasi sentimen antara 0.0 sampai 1.0. Berikan nilai < 0.75 jika berita memiliki sentimen campuran, sarkasme, atau informasi tidak cukup jelas.")

def ekstrak_judul_dan_sumber(raw_title: str):
    # Format Google News biasanya: "Judul Berita - Nama Media"
    if " - " in raw_title:
        parts = raw_title.rsplit(" - ", 1)
        return parts[0].strip(), parts[1].strip()
    return raw_title.strip(), "Google News RSS"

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
    Analisis berita berikut berdasarkan dampaknya terhadap kebijakan publik, reputasi instansi, dan ekosistem digital Indonesia.
    
    Aturan Penilaian:
    - 'Positif': Pemberitaan pencapaian, solusi, edukasi berhasil, atau apresiasi publik.
    - 'Negatif': Kritik, desakan tajam, gangguan layanan, kasus kebocoran data, atau pencatutan nama instansi.
    - 'Netral': Berita informatif/prosedural murni tanpa muatan pujian maupun kritik.
    - Jika berita memiliki sentimen campuran (ada pujian sekaligus kritik tajam) atau konteks kurang jelas, tetapkan skor confidence di bawah 0.75 agar ditinjau oleh analis manusia.
    
    Judul: {judul}
    Isi Berita: {isi}
    """
    for percobaan in range(1, 4):
        try:
            response = client.models.generate_content(
                model=MODEL_VERSION,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=AnalisisBerita,
                    temperature=0.2,
                ),
            )
            return json.loads(response.text)
        except Exception as e:
            print(f"   [Percobaan {percobaan}/3] Gagal menghubungi Gemini API: {e}")
            if percobaan < 3:
                time.sleep(5)  # Tunggu 5 detik sebelum mencoba ulang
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
        judul_bersih, sumber = ekstrak_judul_dan_sumber(entry.title)
        
        if cek_berita_ada(link):
            print(f"[SKIP - Sudah di DB] {judul_bersih[:55]}...")
            continue
            
        tanggal = entry.get("published", "Tidak diketahui")
        print(f"[BARU] Memproses: {judul_bersih[:55]}... ({sumber})")
        
        isi = ambil_isi_berita(link)
        if len(isi) < 100:
            isi = BeautifulSoup(entry.get("summary", judul_bersih), "html.parser").get_text()

        hasil_ai = analisis_dengan_gemini(judul_bersih, isi)
        if hasil_ai:
            # Terapkan aturan ambang penerimaan
            conf = float(hasil_ai.get("confidence", 0.0))
            status_tinjauan = "Diterima Otomatis" if conf >= AMBANG_CONFIDENCE else "Perlu Ditinjau"

            data_tersimpan = {
                "judul": judul_bersih,
                "sumber": sumber,
                "tanggal": tanggal,
                "link": link,
                "ringkasan": hasil_ai["ringkasan"],
                "sentimen": hasil_ai["sentimen"],
                "kategori": hasil_ai["kategori"],
                "urgensi": hasil_ai["urgensi"],
                "confidence": round(conf, 2),
                "status_tinjauan": status_tinjauan,
                "versi_model": MODEL_VERSION
            }
            simpan_berita(data_tersimpan)
            berita_baru += 1
            print(f"   -> Tersimpan! ({hasil_ai['sentimen']} | Conf: {conf:.2f} | {status_tinjauan})")
        
        time.sleep(5)

    print(f"Selesai. {berita_baru} berita baru ditambahkan ke database.\n")
    return berita_baru

if __name__ == "__main__":
    jalankan_pipeline(batas_berita=5)