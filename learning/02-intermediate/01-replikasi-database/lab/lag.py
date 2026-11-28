"""Tulis ke primary, lalu SEGERA baca dari replika. Hitung berapa kali replika 'tertinggal'.

Contoh: python lag.py --tulis 200
"""
import argparse
import statistics
import time

from db import sambung


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tulis", type=int, default=200)
    a = ap.parse_args()
    p, r = sambung("primary"), sambung("replika")
    basi, tunggu = 0, []
    for i in range(a.tulis):
        rid = p.execute("INSERT INTO catatan (isi) VALUES (%s) RETURNING id", (f"lag-{i}",)).fetchone()[0]
        if not r.execute("SELECT 1 FROM catatan WHERE id = %s", (rid,)).fetchone():
            basi += 1
            t = time.perf_counter()
            while not r.execute("SELECT 1 FROM catatan WHERE id = %s", (rid,)).fetchone():
                time.sleep(0.001)
            tunggu.append((time.perf_counter() - t) * 1000)
    print(f"{a.tulis} tulis; baca langsung dari replika belum melihat data: {basi} kali ({100 * basi / a.tulis:.0f}%)")
    if tunggu:
        print(f"waktu sampai data muncul di replika: median {statistics.median(tunggu):.1f} ms, maks {max(tunggu):.1f} ms")


if __name__ == "__main__":
    main()
