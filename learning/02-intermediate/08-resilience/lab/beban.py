"""Beban campuran ke service A: /produk (memanggil B) dan /ringan (tidak memanggil B).

Contoh: python beban.py --klien 30 --durasi 10
"""
import argparse
import collections
import json
import threading
import time
import urllib.error
import urllib.request


def stats_b():
    return json.loads(urllib.request.urlopen("http://b:8081/stats", timeout=5).read())["diterima"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--klien", type=int, default=30)
    ap.add_argument("--durasi", type=float, default=10)
    a = ap.parse_args()
    lat, ok, gagal = collections.defaultdict(list), collections.Counter(), collections.Counter()
    kunci, berhenti = threading.Lock(), time.monotonic() + a.durasi
    b0 = stats_b()

    def pekerja(i):
        path = "/produk" if i % 3 else "/ringan"  # 2/3 klien membuka produk, 1/3 halaman ringan
        while time.monotonic() < berhenti:
            t = time.monotonic()
            try:
                urllib.request.urlopen("http://a:8080" + path, timeout=10).read()
                hasil = True
            except Exception:
                hasil = False
            dt = (time.monotonic() - t) * 1000
            with kunci:
                lat[path].append(dt)
                (ok if hasil else gagal)[path] += 1
            if not hasil:
                time.sleep(0.05)

    th = [threading.Thread(target=pekerja, args=(i,)) for i in range(a.klien)]
    [t.start() for t in th]
    [t.join() for t in th]
    b = stats_b() - b0
    for p in ("/produk", "/ringan"):
        x = sorted(lat[p])
        q = lambda f: x[min(len(x) - 1, int(len(x) * f))] if x else float("nan")
        n = ok[p] + gagal[p]
        print(f"  {p:8s} sukses {ok[p]:5d}  gagal {gagal[p]:5d} ({100 * gagal[p] / max(n, 1):3.0f}%)  "
              f"p50 {q(.5):7.0f} ms  p99 {q(.99):7.0f} ms")
    print(f"  request yang DITERIMA service B: {b} ({b / a.durasi:.0f}/detik); "
          f"rasio terhadap request /produk ke A: {b / max(ok['/produk'] + gagal['/produk'], 1):.1f}×")


if __name__ == "__main__":
    main()
