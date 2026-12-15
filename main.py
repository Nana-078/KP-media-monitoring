from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.templating import Jinja2Templates
from fastapi.responses import JSONResponse
from apscheduler.schedulers.background import BackgroundScheduler
from database import init_db, ambil_semua_berita, ambil_statistik
from scraper import jalankan_pipeline

# Inisialisasi Scheduler untuk Otomasi (Minggu 4)
scheduler = BackgroundScheduler()

def tugas_scraping_otomatis():
    print("\n[SCHEDULER] Menjalankan scraping berita otomatis...")
    jalankan_pipeline(batas_berita=5)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Berjalan saat server dinyalakan
    init_db()
    # Jadwalkan scraping otomatis setiap 2 jam sekali
    scheduler.add_job(tugas_scraping_otomatis, "interval", hours=2, id="job_scraping_komdigi")
    scheduler.start()
    print("[SCHEDULER] Otomasi aktif: Berita akan ditarik otomatis setiap 2 jam.")
    yield
    # Berjalan saat server dimatikan (Ctrl+C)
    scheduler.shutdown()
    print("[SCHEDULER] Otomasi dihentikan.")

app = FastAPI(title="Sistem Media Monitoring AI - Komdigi", lifespan=lifespan)
templates = Jinja2Templates(directory="templates")

@app.get("/")
def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

@app.get("/api/berita")
def get_berita(sentimen: str = "Semua", kategori: str = "Semua"):
    data = ambil_semua_berita(sentimen=sentimen, kategori=kategori)
    stats = ambil_statistik()
    return JSONResponse({"statistik": stats, "berita": data})

@app.post("/api/scrape")
def trigger_scrape(background_tasks: BackgroundTasks):
    background_tasks.add_task(jalankan_pipeline, batas_berita=5)
    return {"status": "Proses pengambilan & analisis berita dimulai di latar belakang. Muat ulang dalam ~25 detik."}

@app.get("/api/status-scheduler")
def status_scheduler():
    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "jadwal_berikutnya": str(job.next_run_time)
        })
    return {"status": "Aktif", "jadwal": jobs}