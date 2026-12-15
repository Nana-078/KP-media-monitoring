import csv
import io
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.templating import Jinja2Templates
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from apscheduler.schedulers.background import BackgroundScheduler
from database import init_db, ambil_semua_berita, ambil_statistik, perbarui_tinjauan
from scraper import jalankan_pipeline

scheduler = BackgroundScheduler()

def tugas_scraping_otomatis():
    print("\n[SCHEDULER] Menjalankan scraping berita otomatis...")
    jalankan_pipeline(batas_berita=5)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    scheduler.add_job(tugas_scraping_otomatis, "interval", hours=2, id="job_scraping_komdigi")
    scheduler.start()
    print("[SCHEDULER] Otomasi aktif: Berita akan ditarik otomatis setiap 2 jam.")
    yield
    scheduler.shutdown()
    print("[SCHEDULER] Otomasi dihentikan.")

app = FastAPI(title="Sistem Media Monitoring AI - Komdigi (v1.1)", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")

class KoreksiTinjauan(BaseModel):
    sentimen: str

@app.get("/")
def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

@app.get("/api/berita")
def get_berita(sentimen: str = "Semua", kategori: str = "Semua", status_tinjauan: str = "Semua"):
    data = ambil_semua_berita(sentimen=sentimen, kategori=kategori, status_tinjauan=status_tinjauan)
    stats = ambil_statistik()
    return JSONResponse({"statistik": stats, "berita": data})

@app.post("/api/berita/{berita_id}/tinjau")
def tinjau_berita(berita_id: int, payload: KoreksiTinjauan):
    perbarui_tinjauan(berita_id=berita_id, sentimen_baru=payload.sentimen)
    return {"status": "Berhasil diperbarui dan diverifikasi manusia."}

@app.get("/api/export/csv")
def export_csv(sentimen: str = "Semua", kategori: str = "Semua", status_tinjauan: str = "Semua"):
    data = ambil_semua_berita(sentimen=sentimen, kategori=kategori, status_tinjauan=status_tinjauan)
    
    output = io.StringIO()
    # Tambahkan BOM UTF-8 agar karakter terbaca rapi saat dibuka langsung di Microsoft Excel
    output.write('\ufeff')
    writer = csv.writer(output, delimiter=';')
    
    writer.writerow([
        "ID", "Judul Berita", "Sumber Media", "Tanggal Publikasi", 
        "Sentimen", "Confidence", "Status Tinjauan", "Kategori", 
        "Urgensi", "Ringkasan AI", "Versi Model", "Waktu Tarik", "Link"
    ])
    
    for row in data:
        writer.writerow([
            row["id"], row["judul"], row["sumber"], row["tanggal"],
            row["sentimen"], row["confidence"], row["status_tinjauan"], row["kategori"],
            row["urgensi"], row["ringkasan"], row["versi_model"], row["created_at"], row["link"]
        ])
    
    output.seek(0)
    headers = {"Content-Disposition": "attachment; filename=Laporan_Media_Monitoring_Komdigi.csv"}
    return StreamingResponse(iter([output.getvalue()]), media_type="text/csv", headers=headers)

@app.post("/api/scrape")
def trigger_scrape(background_tasks: BackgroundTasks):
    background_tasks.add_task(jalankan_pipeline, batas_berita=5)
    return {"status": "Proses pengambilan & analisis berita dimulai di latar belakang. Muat ulang dalam ~25 detik."}

@app.get("/api/status-scheduler")
def status_scheduler():
    jobs = [{"id": j.id, "jadwal_berikutnya": str(j.next_run_time)} for j in scheduler.get_jobs()]
    return {"status": "Aktif", "jadwal": jobs}