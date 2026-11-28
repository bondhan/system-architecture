"""Banyak pembeli serentak memperebutkan stok terbatas. Hitung berapa barang terjual melebihi stok.

Contoh: python stok.py --strategi naif --pembeli 50 --stok 10
  naif         : SELECT stok, cek di aplikasi, lalu UPDATE stok = nilai_baru   (read-modify-write)
  atomik       : UPDATE ... SET stok = stok - 1 WHERE stok > 0   (satu perintah, database yang mengecek)
  for-update   : SELECT ... FOR UPDATE (kunci baris), cek, lalu UPDATE
  serializable : seperti naif, tetapi di isolation SERIALIZABLE, dengan coba-ulang saat bentrok
"""
import argparse
import threading
import time

import psycopg

from db import sambung


def beli(strategi, hasil, mulai):
    c = sambung(autocommit=False)
    mulai.wait()
    for percobaan in range(20):
        try:
            if strategi == "serializable":
                c.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
            if strategi == "atomik":
                ok = c.execute("UPDATE barang SET stok = stok - 1 WHERE id = 1 AND stok > 0 RETURNING stok").fetchone()
            else:
                kunci = " FOR UPDATE" if strategi == "for-update" else ""
                stok = c.execute(f"SELECT stok FROM barang WHERE id = 1{kunci}").fetchone()[0]
                time.sleep(0.005)  # jeda kecil, seperti aplikasi yang memeriksa sesuatu sebelum menulis
                ok = stok > 0
                if ok:
                    c.execute("UPDATE barang SET stok = %s WHERE id = 1", (stok - 1,))
            if ok:
                c.execute("INSERT INTO terjual DEFAULT VALUES")
            c.commit()
            hasil["coba_ulang"] += percobaan
            return
        except psycopg.errors.SerializationFailure:
            c.rollback()  # bentrok: database menolak salah satu transaksi; coba lagi
    hasil["menyerah"] += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategi", choices=["naif", "atomik", "for-update", "serializable"], default="naif")
    ap.add_argument("--pembeli", type=int, default=50)
    ap.add_argument("--stok", type=int, default=10)
    a = ap.parse_args()
    with sambung() as c:
        c.execute("DROP TABLE IF EXISTS barang, terjual; CREATE TABLE barang (id int PRIMARY KEY, stok int NOT NULL);"
                  "CREATE TABLE terjual (id serial PRIMARY KEY)")
        c.execute("INSERT INTO barang VALUES (1, %s)", (a.stok,))
    hasil, mulai = {"coba_ulang": 0, "menyerah": 0}, threading.Barrier(a.pembeli)
    t0 = time.perf_counter()
    th = [threading.Thread(target=beli, args=(a.strategi, hasil, mulai)) for _ in range(a.pembeli)]
    [t.start() for t in th]
    [t.join() for t in th]
    with sambung() as c:
        terjual = c.execute("SELECT count(*) FROM terjual").fetchone()[0]
        sisa = c.execute("SELECT stok FROM barang WHERE id = 1").fetchone()[0]
    print(f"strategi={a.strategi:12s} stok awal {a.stok}, {a.pembeli} pembeli → terjual {terjual:3d} "
          f"(kelebihan jual {max(0, terjual - a.stok):3d}), sisa stok {sisa}, coba-ulang {hasil['coba_ulang']}, "
          f"{(time.perf_counter() - t0) * 1000:.0f} ms")


if __name__ == "__main__":
    main()
