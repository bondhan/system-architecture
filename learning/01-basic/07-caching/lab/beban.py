"""Load test halaman produk dengan pola populer 80/20 (sebagian kecil produk paling sering dibuka).

Contoh: python beban.py --klien 20 --durasi 8
"""
import argparse
import json
import os
import random
import statistics
import threading
import time
import urllib.request

BASE = os.environ.get("TARGET_URL", "http://app:8080")


def stats():
    with urllib.request.urlopen(BASE + "/stats", timeout=5) as r:
        return json.loads(r.read())


def pilih_produk(rnd):
    # 80% request ke 20 produk terpopuler (2% katalog), sisanya acak ke 1000 produk
    return rnd.randint(1, 20) if rnd.random() < 0.8 else rnd.randint(1, 1000)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--klien", type=int, default=20)
    ap.add_argument("--durasi", type=float, default=8)
    a = ap.parse_args()
    lat, err, lock = [], [0], threading.Lock()
    awal = stats()
    berhenti = time.monotonic() + a.durasi

    def pekerja(seed):
        rnd = random.Random(seed)
        while time.monotonic() < berhenti:
            t = time.monotonic()
            try:
                with urllib.request.urlopen(f"{BASE}/produk/{pilih_produk(rnd)}", timeout=10) as r:
                    r.read()
                with lock:
                    lat.append((time.monotonic() - t) * 1000)
            except Exception:
                with lock:
                    err[0] += 1

    t0 = time.monotonic()
    th = [threading.Thread(target=pekerja, args=(i,)) for i in range(a.klien)]
    [t.start() for t in th]
    [t.join() for t in th]
    lama = time.monotonic() - t0
    akhir = stats()
    hit, miss, db = (akhir[k] - awal[k] for k in ("hit", "miss", "db"))
    lat.sort()
    q = lambda p: lat[min(len(lat) - 1, int(len(lat) * p))] if lat else float("nan")
    rasio = f"{100 * hit / (hit + miss):.0f}%" if hit + miss else "-"
    print(f"rps={len(lat) / lama:.0f} p50={q(.5):.1f}ms p99={q(.99):.1f}ms error={err[0]} "
          f"hit_ratio={rasio} query_db={db} ({db / lama:.0f}/detik)")


if __name__ == "__main__":
    main()
