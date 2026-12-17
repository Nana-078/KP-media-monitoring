import csv
import io
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.templating import Jinja2Templates
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from apscheduler.schedulers.background import BackgroundScheduler
from database import init_db, ambil_semua_data, ambil_statistik, perbarui_tinjauan, hapus_semua_data
from scraper import jalankan_pipeline_berita
from youtube_scraper import jalankan_pipeline_komentar

scheduler = BackgroundScheduler()

def tugas_scraping_otomatis():
    print("\n[SCHEDULER] Menjalankan penarikan berita baru otomatis...")
    jalankan_pipeline_berita(kata_kunci="Komdigi", target_berita_baru=10)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler.add_job(tugas_scraping_otomatis, "interval", hours=2, id="job_scraping_komdigi")
    scheduler.start()
    print("[SCHEDULER] Otomasi aktif: Berita baru ditarik otomatis setiap 2 jam.")
    yield
    scheduler.shutdown()
    print("[SCHEDULER] Otomasi dihentikan.")

app = FastAPI(title="Sistem Media Monitoring & Opini Publik AI - Komdigi", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")

class RequestScrapeBerita(BaseModel):
    kata_kunci: str = "Komdigi"

class RequestScrapeKomentar(BaseModel):
    youtube_url: str
    topik: str = "Opini Publik YouTube"

class KoreksiTinjauan(BaseModel):
    sentimen: str

@app.get("/")
def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

@app.get("/api/data")
def get_data(
    jenis_sumber: str = "Semua",
    sumber: str = "Semua",
    sentimen: str = "Semua",
    kategori: str = "Semua",
    status_tinjauan: str = "Semua",
    kata_kunci: str = ""
):
    data = ambil_semua_data(
        jenis_sumber=jenis_sumber,
        sumber=sumber,
        sentimen=sentimen,
        kategori=kategori,
        status_tinjauan=status_tinjauan,
        kata_kunci=kata_kunci
    )
    stats = ambil_statistik(jenis_sumber=jenis_sumber)
    return JSONResponse({"statistik": stats, "data": data})

@app.post("/api/data/{data_id}/tinjau")
def tinjau_data(data_id: int, payload: KoreksiTinjauan):
    perbarui_tinjauan(data_id=data_id, sentimen_baru=payload.sentimen)
    return {"status": "Label berhasil diperbarui dan diverifikasi manusia."}

@app.delete("/api/data/bersihkan")
def bersihkan_data():
    hapus_semua_data()
    return {"status": "Seluruh data berhasil dibersihkan."}

@app.get("/api/export/csv")
def export_csv(
    jenis_sumber: str = "Semua",
    sumber: str = "Semua",
    sentimen: str = "Semua",
    kategori: str = "Semua",
    status_tinjauan: str = "Semua",
    kata_kunci: str = ""
):
    data = ambil_semua_data(
        jenis_sumber=jenis_sumber,
        sumber=sumber,
        sentimen=sentimen,
        kategori=kategori,
        status_tinjauan=status_tinjauan,
        kata_kunci=kata_kunci
    )
    output = io.StringIO()
    output.write('\ufeff')
    writer = csv.writer(output, delimiter=';')
    writer.writerow([
        "ID", "Jenis Sumber", "Judul / Komentar", "Sumber / Penulis", "Topik",
        "Tanggal", "Sentimen", "Confidence", "Status Tinjauan", "Kategori", "Urgensi", "Ringkasan AI", "Link"
    ])
    for row in data:
        writer.writerow([
            row["id"], row["jenis_sumber"], row["judul"], row["sumber"], row["kata_kunci"],
            row["tanggal"], row["sentimen"], row["confidence"], row["status_tinjauan"],
            row["kategori"], row["urgensi"], row["ringkasan"], row["link"]
        ])
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=Laporan_Monitoring_Komdigi.csv"}
    )

@app.post("/api/scrape")
def trigger_scrape_berita(payload: RequestScrapeBerita, background_tasks: BackgroundTasks):
    topik = payload.kata_kunci.strip() or "Komdigi"
    background_tasks.add_task(jalankan_pipeline_berita, kata_kunci=topik, target_berita_baru=10)
    return {"status": f"Menarik hingga 10 berita BARU untuk topik '{topik}' di latar belakang (~50 detik)..."}

@app.post("/api/scrape-komentar")
def trigger_scrape_komentar(payload: RequestScrapeKomentar, background_tasks: BackgroundTasks):
    url = payload.youtube_url.strip()
    topik = payload.topik.strip() or "Opini Publik YouTube"
    background_tasks.add_task(jalankan_pipeline_komentar, youtube_url=url, label_topik=topik, target_komentar_baru=10)
    return {"status": f"Menarik hingga 10 komentar publik BARU dari YouTube (~50 detik)..."}