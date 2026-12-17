import time
import urllib.parse
import feedparser
import requests
from bs4 import BeautifulSoup
from database import init_db, cek_data_ada, simpan_data
from analyzer import analisis_teks_dengan_gemini

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

def ekstrak_judul_dan_sumber(raw_title: str):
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

def jalankan_pipeline_berita(kata_kunci: str = "Komdigi", target_berita_baru: int = 5):
    init_db()
    query_bersih = kata_kunci.strip() if kata_kunci and kata_kunci.strip() else "Komdigi"
    query_encoded = urllib.parse.quote(query_bersih)
    rss_url = f"https://news.google.com/rss/search?q={query_encoded}&hl=id&gl=ID&ceid=ID:id"

    print(f"[{time.strftime('%H:%M:%S')}] Menelusuri RSS berita untuk topik: '{query_bersih}'...")
    
    try:
        resp = requests.get(rss_url, headers=HEADERS, timeout=15)
        feed = feedparser.parse(resp.content)
    except Exception as e:
        print(f"Gagal mengakses RSS feed: {e}")
        return 0

    berita_baru = 0
    dilewati = 0

    for entry in feed.entries:
        if berita_baru >= target_berita_baru:
            break

        link = entry.link
        judul_bersih, sumber = ekstrak_judul_dan_sumber(entry.title)
        
        if cek_data_ada(link):
            dilewati += 1
            continue
            
        tanggal = entry.get("published", "Tidak diketahui")
        print(f"[BARU {berita_baru + 1}/{target_berita_baru}] {judul_bersih[:55]}... ({sumber})")
        
        isi = ambil_isi_berita(link)
        if len(isi) < 100:
            isi = BeautifulSoup(entry.get("summary", judul_bersih), "html.parser").get_text()

        hasil_ai = analisis_teks_dengan_gemini(judul_bersih, isi, jenis_sumber="Berita Media")
        if hasil_ai:
            data_tersimpan = {
                "jenis_sumber": "Berita Media",
                "judul": judul_bersih,
                "sumber": sumber,
                "kata_kunci": query_bersih,
                "tanggal": tanggal,
                "link": link,
                "ringkasan": hasil_ai["ringkasan"],
                "sentimen": hasil_ai["sentimen"],
                "kategori": hasil_ai["kategori"],
                "urgensi": hasil_ai["urgensi"],
                "confidence": hasil_ai["confidence"],
                "status_tinjauan": hasil_ai["status_tinjauan"],
                "versi_model": hasil_ai["versi_model"]
            }
            simpan_data(data_tersimpan)
            berita_baru += 1
            print(f"   -> Tersimpan! ({hasil_ai['sentimen']} | Conf: {hasil_ai['confidence']} | {hasil_ai['status_tinjauan']})")
        
        time.sleep(5)

    print(f"Selesai. {berita_baru} berita BARU ditambahkan ({dilewati} berita lama dilewati otomatis).\n")
    return berita_baru

if __name__ == "__main__":
    jalankan_pipeline_berita(kata_kunci="Komdigi", target_berita_baru=5)