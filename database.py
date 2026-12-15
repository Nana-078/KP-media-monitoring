import sqlite3
from datetime import datetime

DB_NAME = "berita_komdigi.db"

def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS berita (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            judul TEXT NOT NULL,
            sumber TEXT,
            tanggal TEXT,
            link TEXT UNIQUE NOT NULL,
            ringkasan TEXT,
            sentimen TEXT,
            kategori TEXT,
            urgensi TEXT,
            confidence REAL,
            status_tinjauan TEXT,
            versi_model TEXT,
            created_at TEXT
        )
    """)
    conn.commit()
    conn.close()

def cek_berita_ada(link: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM berita WHERE link = ?", (link,))
    ada = cursor.fetchone() is not None
    conn.close()
    return ada

def simpan_berita(data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO berita (
                judul, sumber, tanggal, link, ringkasan, sentimen, 
                kategori, urgensi, confidence, status_tinjauan, versi_model, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data["judul"],
            data["sumber"],
            data["tanggal"],
            data["link"],
            data["ringkasan"],
            data["sentimen"],
            data["kategori"],
            data["urgensi"],
            data["confidence"],
            data["status_tinjauan"],
            data["versi_model"],
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        conn.commit()
    except sqlite3.IntegrityError:
        pass
    finally:
        conn.close()

def perbarui_tinjauan(berita_id: int, sentimen_baru: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE berita 
        SET sentimen = ?, status_tinjauan = 'Terverifikasi Manusia'
        WHERE id = ?
    """, (sentimen_baru, berita_id))
    conn.commit()
    conn.close()

def ambil_semua_berita(sentimen: str = None, kategori: str = None, status_tinjauan: str = None):
    conn = get_connection()
    cursor = conn.cursor()
    
    query = "SELECT * FROM berita WHERE 1=1"
    params = []
    
    if sentimen and sentimen != "Semua":
        query += " AND sentimen = ?"
        params.append(sentimen)
    if kategori and kategori != "Semua":
        query += " AND kategori = ?"
        params.append(kategori)
    if status_tinjauan and status_tinjauan != "Semua":
        query += " AND status_tinjauan = ?"
        params.append(status_tinjauan)
        
    query += " ORDER BY id DESC"
    
    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def ambil_statistik():
    conn = get_connection()
    cursor = conn.cursor()
    
    # Hanya hitung sentimen untuk data yang lolos aturan penerimaan / terverifikasi
    cursor.execute("""
        SELECT sentimen, COUNT(*) as jumlah 
        FROM berita 
        WHERE status_tinjauan != 'Perlu Ditinjau'
        GROUP BY sentimen
    """)
    sentimen_counts = {row["sentimen"]: row["jumlah"] for row in cursor.fetchall()}
    
    cursor.execute("SELECT COUNT(*) as total FROM berita")
    total_masuk = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) as total FROM berita WHERE status_tinjauan = 'Perlu Ditinjau'")
    perlu_ditinjau = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) as total FROM berita WHERE urgensi = 'Tinggi'")
    urgensi_tinggi = cursor.fetchone()["total"]

    cursor.execute("SELECT MIN(created_at) as awal, MAX(created_at) as akhir FROM berita")
    periode = cursor.fetchone()
    
    conn.close()
    terklasifikasi = sum(sentimen_counts.values())
    return {
        "total_masuk": total_masuk,
        "terklasifikasi": terklasifikasi,
        "perlu_ditinjau": perlu_ditinjau,
        "Positif": sentimen_counts.get("Positif", 0),
        "Negatif": sentimen_counts.get("Negatif", 0),
        "Netral": sentimen_counts.get("Netral", 0),
        "urgensi_tinggi": urgensi_tinggi,
        "periode_awal": periode["awal"] or "-",
        "periode_akhir": periode["akhir"] or "-"
    }