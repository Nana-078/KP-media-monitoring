import time
from itertools import islice
from youtube_comment_downloader import YoutubeCommentDownloader, SORT_BY_RECENT
from database import init_db, cek_data_ada, simpan_data
from analyzer import analisis_teks_dengan_gemini

def jalankan_pipeline_komentar(youtube_url: str, label_topik: str = "Komentar YouTube", target_komentar_baru: int = 5):
    init_db()
    downloader = YoutubeCommentDownloader()
    
    print(f"[{time.strftime('%H:%M:%S')}] Menarik komentar publik dari YouTube: {youtube_url}...")
    
    try:
        generator = downloader.get_comments_from_url(youtube_url, sort_by=SORT_BY_RECENT)
    except Exception as e:
        print(f"Gagal mengakses komentar YouTube: {e}")
        return 0

    komentar_baru = 0
    dilewati = 0

    # Periksa hingga maksimal 60 komentar terbaru untuk mendapatkan sejumlah target_komentar_baru
    for comment in islice(generator, 60):
        if komentar_baru >= target_komentar_baru:
            break

        cid = comment.get("cid", "")
        teks_komentar = comment.get("text", "").strip()
        penulis = comment.get("author", "Warganet")
        waktu = comment.get("time", "Baru-baru ini")

        # Seleksi relevansi & kualitas: lewati komentar terlalu pendek (< 15 karakter)
        if len(teks_komentar) < 15:
            continue

        # Gunakan URL unik per komentar untuk deduplikasi di database
        link_unik = f"{youtube_url}#comment-{cid}" if cid else f"{youtube_url}#{hash(teks_komentar)}"

        if cek_data_ada(link_unik):
            dilewati += 1
            continue

        print(f"[KOMENTAR {komentar_baru + 1}/{target_komentar_baru}] @{penulis}: {teks_komentar[:55]}...")

        hasil_ai = analisis_teks_dengan_gemini(
            judul_atau_penulis=f"Komentar oleh {penulis}",
            isi_teks=teks_komentar,
            jenis_sumber="Komentar Publik"
        )

        if hasil_ai:
            data_tersimpan = {
                "jenis_sumber": "Komentar Publik",
                "judul": teks_komentar[:140] + ("..." if len(teks_komentar) > 140 else ""),
                "sumber": f"YouTube ({penulis})",
                "kata_kunci": label_topik.strip() or "Komentar YouTube",
                "tanggal": waktu,
                "link": link_unik,
                "ringkasan": hasil_ai["ringkasan"],
                "sentimen": hasil_ai["sentimen"],
                "kategori": hasil_ai["kategori"],
                "urgensi": hasil_ai["urgensi"],
                "confidence": hasil_ai["confidence"],
                "status_tinjauan": hasil_ai["status_tinjauan"],
                "versi_model": hasil_ai["versi_model"]
            }
            simpan_data(data_tersimpan)
            komentar_baru += 1
            print(f"   -> Tersimpan! ({hasil_ai['sentimen']} | Conf: {hasil_ai['confidence']} | {hasil_ai['status_tinjauan']})")

        time.sleep(5)

    print(f"Selesai. {komentar_baru} komentar BARU ditambahkan ({dilewati} komentar lama dilewati).\n")
    return komentar_baru