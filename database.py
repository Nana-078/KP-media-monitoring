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
        CREATE TABLE IF NOT EXISTS data_monitoring (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            jenis_sumber TEXT NOT NULL,
            judul TEXT NOT NULL,
            sumber TEXT,
            kata_kunci TEXT,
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

def cek_data_ada(link: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT 1 FROM data_monitoring WHERE link = ?", (link,))
    ada = cursor.fetchone() is not None
    conn.close()
    return ada

def simpan_data(data: dict):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO data_monitoring (
                jenis_sumber, judul, sumber, kata_kunci, tanggal, link, 
                ringkasan, sentimen, kategori, urgensi, confidence, 
                status_tinjauan, versi_model, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get("jenis_sumber", "Berita Media"),
            data["judul"],
            data["sumber"],
            data.get("kata_kunci", "Komdigi"),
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

def perbarui_tinjauan(data_id: int, sentimen_baru: str):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE data_monitoring 
        SET sentimen = ?, status_tinjauan = 'Terverifikasi Manusia'
        WHERE id = ?
    """, (sentimen_baru, data_id))
    conn.commit()
    conn.close()

def hapus_semua_data():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM data_monitoring")
    cursor.execute("DELETE FROM sqlite_sequence WHERE name='data_monitoring'")
    conn.commit()
    conn.close()

def ambil_semua_data(
    jenis_sumber: str = "Semua",
    sumber: str = "Semua",
    sentimen: str = "Semua",
    kategori: str = "Semua",
    status_tinjauan: str = "Semua",
    kata_kunci: str = ""
):
    conn = get_connection()
    cursor = conn.cursor()
    
    query = "SELECT * FROM data_monitoring WHERE 1=1"
    params = []
    
    if jenis_sumber and jenis_sumber != "Semua":
        query += " AND jenis_sumber = ?"
        params.append(jenis_sumber)
    if sumber and sumber != "Semua":
        query += " AND sumber = ?"
        params.append(sumber)
    if sentimen and sentimen != "Semua":
        query += " AND sentimen = ?"
        params.append(sentimen)
    if kategori and kategori != "Semua":
        query += " AND kategori = ?"
        params.append(kategori)
    if status_tinjauan and status_tinjauan != "Semua":
        query += " AND status_tinjauan = ?"
        params.append(status_tinjauan)
    if kata_kunci and kata_kunci.strip() != "":
        query += " AND (judul LIKE ? OR ringkasan LIKE ? OR kata_kunci LIKE ?)"
        pola = f"%{kata_kunci.strip()}%"
        params.extend([pola, pola, pola])
        
    query += " ORDER BY id DESC"
    
    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows

def ambil_statistik(jenis_sumber: str = "Semua"):
    conn = get_connection()
    cursor = conn.cursor()

    where_sumber = ""
    params = []
    if jenis_sumber and jenis_sumber != "Semua":
        where_sumber = " AND jenis_sumber = ?"
        params.append(jenis_sumber)
    
    cursor.execute(f"""
        SELECT sentimen, COUNT(*) as jumlah 
        FROM data_monitoring 
        WHERE status_tinjauan != 'Perlu Ditinjau'{where_sumber}
        GROUP BY sentimen
    """, params)
    sentimen_counts = {row["sentimen"]: row["jumlah"] for row in cursor.fetchall()}
    
    cursor.execute(f"SELECT COUNT(*) as total FROM data_monitoring WHERE 1=1{where_sumber}", params)
    total_masuk = cursor.fetchone()["total"]

    cursor.execute(f"SELECT COUNT(*) as total FROM data_monitoring WHERE status_tinjauan = 'Perlu Ditinjau'{where_sumber}", params)
    perlu_ditinjau = cursor.fetchone()["total"]

    cursor.execute(f"SELECT COUNT(*) as total FROM data_monitoring WHERE urgensi = 'Tinggi'{where_sumber}", params)
    urgensi_tinggi = cursor.fetchone()["total"]

    cursor.execute(f"""
        SELECT sumber, COUNT(*) as jumlah
        FROM data_monitoring
        WHERE 1=1{where_sumber}
        GROUP BY sumber
        ORDER BY jumlah DESC
        LIMIT 5
    """, params)
    top_sumber = [dict(row) for row in cursor.fetchall()]

    # Ambil seluruh daftar sumber unik untuk dropdown Filter Website/Kanal
    cursor.execute(f"""
        SELECT DISTINCT sumber
        FROM data_monitoring
        WHERE sumber IS NOT NULL AND sumber != ''{where_sumber}
        ORDER BY sumber ASC
    """, params)
    daftar_sumber = [row["sumber"] for row in cursor.fetchall()]
    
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
        "top_sumber": top_sumber,
        "daftar_sumber": daftar_sumber
    }