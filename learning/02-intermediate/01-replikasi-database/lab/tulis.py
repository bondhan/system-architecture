"""Tulis N baris ke satu server dan laporkan hasilnya.

Contoh: python tulis.py --baris 100 --label sebelum-failover
Klien membatalkan sendiri sebuah INSERT yang tertahan lebih dari 3 detik. Perhatikan pesan
WARNING dari server: pada replikasi sinkron, pembatalan TIDAK membatalkan COMMIT di primary.
"""
import argparse
import threading
import time

import psycopg

from db import sambung


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="primary")
    ap.add_argument("--baris", type=int, default=100)
    ap.add_argument("--label", default="uji")
    a = ap.parse_args()
    try:
        c = sambung(a.host)
    except psycopg.Error as e:
        print(f"{a.host} tidak terjangkau: {type(e).__name__}")
        return
    peringatan = []
    c.add_notice_handler(lambda d: peringatan.append(d.message_primary))
    ok = tertahan = gagal = 0
    t0 = time.perf_counter()
    for i in range(a.baris):
        batal = threading.Timer(3.0, c.cancel_safe)
        batal.start()
        t = time.perf_counter()
        try:
            c.execute("INSERT INTO catatan (isi) VALUES (%s)", (f"{a.label}-{i}",))
            if time.perf_counter() - t > 2.9:
                tertahan += 1
                print(f"  tulis #{i}: tertahan 3 s lalu dibatalkan klien")
            else:
                ok += 1
        except psycopg.Error as e:
            gagal += 1
            print(f"  tulis #{i} gagal: {type(e).__name__}: {str(e).splitlines()[0][:90]}")
        finally:
            batal.cancel()
        if tertahan + gagal >= 2:
            print("  (berhenti setelah 2 masalah)")
            break
    for p in dict.fromkeys(peringatan):
        print(f"  WARNING dari server: {p}")
    print(f"label={a.label}: {ok} selesai normal, {tertahan} tertahan, {gagal} gagal, {time.perf_counter() - t0:.1f} s")


if __name__ == "__main__":
    main()
