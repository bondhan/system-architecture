"""Kirim N checkout dengan K klien bersamaan, laporkan latency dan hasil.

Contoh: python beban.py --checkout 200 --klien 20
"""
import argparse
import collections
import concurrent.futures as cf
import time
import urllib.error
import urllib.request


def satu():
    t = time.monotonic()
    try:
        with urllib.request.urlopen(urllib.request.Request("http://api:8080/checkout", method="POST"), timeout=10) as r:
            kode = r.status
    except urllib.error.HTTPError as e:
        kode = e.code
    except Exception:
        kode = "putus"
    return (time.monotonic() - t) * 1000, kode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkout", type=int, default=200)
    ap.add_argument("--klien", type=int, default=20)
    a = ap.parse_args()
    t0 = time.monotonic()
    with cf.ThreadPoolExecutor(a.klien) as ex:
        hasil = list(ex.map(lambda _: satu(), range(a.checkout)))
    lama = time.monotonic() - t0
    lat = sorted(h[0] for h in hasil)
    kode = collections.Counter(h[1] for h in hasil)
    q = lambda p: lat[min(len(lat) - 1, int(len(lat) * p))]
    print(f"{a.checkout} checkout dalam {lama:.1f} s ({a.checkout / lama:.0f}/detik): "
          f"p50={q(.5):.0f}ms p99={q(.99):.0f}ms status={dict(kode)}")


if __name__ == "__main__":
    main()
