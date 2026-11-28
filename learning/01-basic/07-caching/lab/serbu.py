"""Simulasi cache stampede: N request serentak ke produk yang entri cache-nya baru saja kedaluwarsa.

Contoh: python serbu.py --serentak 50
"""
import argparse
import json
import os
import threading
import urllib.request

import redis

BASE = os.environ.get("TARGET_URL", "http://app:8080")


def stats():
    with urllib.request.urlopen(BASE + "/stats", timeout=5) as r:
        return json.loads(r.read())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serentak", type=int, default=50)
    a = ap.parse_args()
    redis.Redis(host="redis").delete("produk:1")  # anggap TTL baru habis
    awal = stats()["db"]
    mulai = threading.Barrier(a.serentak)

    def tembak():
        mulai.wait()  # semua berangkat di saat yang sama
        with urllib.request.urlopen(f"{BASE}/produk/1", timeout=10) as r:
            r.read()

    th = [threading.Thread(target=tembak) for _ in range(a.serentak)]
    [t.start() for t in th]
    [t.join() for t in th]
    print(f"{a.serentak} request serentak ke produk:1 → query ke database: {stats()['db'] - awal}")


if __name__ == "__main__":
    main()
