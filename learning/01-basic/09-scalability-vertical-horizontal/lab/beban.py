"""Load test: rps, p50, p99, error, dan jumlah instance yang terlihat.

Contoh: python beban.py --klien 40 --durasi 8 --ulang 3
"""
import argparse
import os
import statistics
import threading
import time
import urllib.request

BASE = os.environ.get("TARGET_URL", "http://lb")


def putaran(klien, durasi):
    lat, err, inst, lock = [], [0], set(), threading.Lock()
    berhenti = time.monotonic() + durasi

    def pekerja():
        while time.monotonic() < berhenti:
            t = time.monotonic()
            try:
                with urllib.request.urlopen(BASE + "/halaman", timeout=15) as r:
                    r.read()
                    nama = r.headers.get("X-Instance")
                with lock:
                    lat.append((time.monotonic() - t) * 1000)
                    inst.add(nama)
            except Exception:
                with lock:
                    err[0] += 1

    t0 = time.monotonic()
    th = [threading.Thread(target=pekerja) for _ in range(klien)]
    [t.start() for t in th]
    [t.join() for t in th]
    lat.sort()
    q = lambda p: lat[min(len(lat) - 1, int(len(lat) * p))] if lat else float("nan")
    return len(lat) / (time.monotonic() - t0), q(.5), q(.99), err[0], len(inst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--klien", type=int, default=40)
    ap.add_argument("--durasi", type=float, default=8)
    ap.add_argument("--ulang", type=int, default=3)
    a = ap.parse_args()
    putaran(a.klien, 2)  # pemanasan
    hasil = [putaran(a.klien, a.durasi) for _ in range(a.ulang)]
    med = lambda i: statistics.median(h[i] for h in hasil)
    print(f"instance={hasil[-1][4]} rps={med(0):.0f} (min {min(h[0] for h in hasil):.0f}, maks {max(h[0] for h in hasil):.0f}) "
          f"p50={med(1):.0f}ms p99={med(2):.0f}ms error={med(3):.0f}")


if __name__ == "__main__":
    main()
