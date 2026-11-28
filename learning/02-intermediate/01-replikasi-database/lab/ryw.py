"""Read-your-writes: pengguna mengubah alamat lalu langsung membuka halaman profilnya.

Contoh: python ryw.py --mode naif | primary | lsn
  naif    : tulis ke primary, baca dari replika
  primary : setelah menulis, baca dari primary (untuk pengguna itu, sementara waktu)
  lsn     : catat posisi WAL setelah tulis; tunggu replika mencapai posisi itu, baru baca dari replika
"""
import argparse
import time

from db import sambung


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["naif", "primary", "lsn"], default="naif")
    ap.add_argument("--ulang", type=int, default=100)
    a = ap.parse_args()
    p, r = sambung("primary"), sambung("replika")
    p.execute("CREATE TABLE IF NOT EXISTS profil (id int PRIMARY KEY, alamat text)")
    p.execute("INSERT INTO profil VALUES (1, 'awal') ON CONFLICT DO NOTHING")
    time.sleep(1)  # biarkan tabel sampai ke replika dulu
    salah, t0 = 0, time.perf_counter()
    for i in range(a.ulang):
        alamat = f"Jl. Mawar {i}-{time.time_ns()}"
        p.execute("UPDATE profil SET alamat = %s WHERE id = 1", (alamat,))
        if a.mode == "primary":
            dibaca = p.execute("SELECT alamat FROM profil WHERE id = 1").fetchone()[0]
        else:
            if a.mode == "lsn":
                lsn = p.execute("SELECT pg_current_wal_lsn()").fetchone()[0]
                while not r.execute("SELECT pg_last_wal_replay_lsn() >= %s::pg_lsn", (lsn,)).fetchone()[0]:
                    time.sleep(0.001)
            dibaca = r.execute("SELECT alamat FROM profil WHERE id = 1").fetchone()[0]
        salah += dibaca != alamat
    ms = (time.perf_counter() - t0) * 1000 / a.ulang
    print(f"mode={a.mode:8s} pengguna melihat alamat LAMA: {salah}/{a.ulang}   rata-rata {ms:.1f} ms per ubah+lihat")


if __name__ == "__main__":
    main()
