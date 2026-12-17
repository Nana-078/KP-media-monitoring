import os
import time
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

MODEL_VERSION = "gemini-3.5-flash-lite"
AMBANG_CONFIDENCE = 0.75

class HasilAnalisisAI(BaseModel):
    ringkasan: str = Field(
        description="Ringkasan inti teks dalam 1-2 kalimat padat bahasa Indonesia dengan mempertahankan konteks negasi."
    )
    sentimen: str = Field(
        description="Klasifikasi sentimen: 'Positif', 'Negatif', atau 'Netral'. Jangan gunakan Netral sebagai penampung teks yang meragukan atau bercampur; turunkan skor confidence saja."
    )
    kategori: str = Field(
        description="Kategori topik: 'Infrastruktur Digital', 'Keamanan Siber', 'Regulasi & Kebijakan', 'Hoaks/Disinformasi', atau 'Umum'."
    )
    urgensi: str = Field(
        description="Tingkat urgensi isu untuk ditindaklanjuti: 'Rendah', 'Sedang', atau 'Tinggi'."
    )
    confidence: float = Field(
        description="Skor keyakinan klasifikasi sentimen (0.0 - 1.0). Berikan nilai < 0.75 jika teks mengandung sarkasme, sentimen campuran, atau konteks terlalu singkat/ambigu."
    )

def analisis_teks_dengan_gemini(judul_atau_penulis: str, isi_teks: str, jenis_sumber: str = "Berita Media") -> dict:
    prompt = f"""
    Anda adalah analis media dan opini publik untuk Kementerian Komunikasi dan Digital (Komdigi).
    Jenis data yang dianalisis: {jenis_sumber}

    Aturan Klasifikasi Sentimen (Wajib Dipatuhi):
    - 'Positif': Apresiasi, pencapaian, dukungan, atau kepuasan terhadap kebijakan/layanan Komdigi.
    - 'Negatif': Kritik, keluhan layanan, desakan keras, laporan penipuan/hoaks, atau ketidakpuasan publik.
    - 'Netral': Informasi prosedural atau pertanyaan faktual murni tanpa muatan pujian maupun kritik.
    - Aturan Ambang Keraguan: Jika teks bersifat campuran (ada pujian sekaligus keluhan), mengandung sarkasme/sindiran, atau konteksnya terlalu singkat untuk dipastikan, tetapkan skor 'confidence' di bawah 0.75 agar masuk antrean tinjauan manusia.

    Judul / Penulis: {judul_atau_penulis}
    Teks Lengkap: {isi_teks}
    """
    for percobaan in range(1, 4):
        try:
            response = client.models.generate_content(
                model=MODEL_VERSION,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=HasilAnalisisAI,
                    temperature=0.2,
                ),
            )
            hasil = json.loads(response.text)
            conf = float(hasil.get("confidence", 0.0))
            hasil["confidence"] = round(conf, 2)
            hasil["status_tinjauan"] = "Diterima Otomatis" if conf >= AMBANG_CONFIDENCE else "Perlu Ditinjau"
            hasil["versi_model"] = MODEL_VERSION
            return hasil
        except Exception as e:
            print(f"   [Percobaan {percobaan}/3] Gagal menghubungi Gemini API: {e}")
            if percobaan < 3:
                time.sleep(5)
    return None