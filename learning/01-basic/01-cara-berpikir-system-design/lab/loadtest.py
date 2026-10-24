"""Load test mini (hanya library standar).

Contoh: python loadtest.py --concurrency 20 --duration 8 --repeat 3
Melaporkan throughput (rps), latency p50/p95/p99, dan jumlah error.
Hasil di laptop berisik: baca TREN dan RASIO, bukan angka mutlak (BL-18).
"""
import argparse
import os
import statistics
import threading
import time
import urllib.request


def persentil(data, p):
    if not data:
        return float("nan")
    data = sorted(data)
    return data[min(len(data) - 1, int(len(data) * p / 100))]


def satu_putaran(url, concurrency, duration):
    latencies, errors = [], [0]
    lock = threading.Lock()
    berhenti = time.monotonic() + duration

    def pekerja():
        while time.monotonic() < berhenti:
            mulai = time.monotonic()
            try:
                with urllib.request.urlopen(url, timeout=5) as r:
                    r.read()
                dt = (time.monotonic() - mulai) * 1000
                with lock:
                    latencies.append(dt)
            except Exception:
                with lock:
                    errors[0] += 1

    t0 = time.monotonic()
    threads = [threading.Thread(target=pekerja) for _ in range(concurrency)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    lama = time.monotonic() - t0
    return {
        "rps": len(latencies) / lama,
        "p50": persentil(latencies, 50),
        "p95": persentil(latencies, 95),
        "p99": persentil(latencies, 99),
        "error": errors[0],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=os.environ.get("TARGET_URL", "http://localhost:8080") + "/produk")
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--duration", type=float, default=8)
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--warmup", type=float, default=2)
    a = ap.parse_args()

    print(f"pemanasan {a.warmup}s ...", flush=True)
    satu_putaran(a.url, a.concurrency, a.warmup)  # hasil dibuang

    hasil = []
    for i in range(a.repeat):
        r = satu_putaran(a.url, a.concurrency, a.duration)
        hasil.append(r)
        print(f"putaran {i + 1}: rps={r['rps']:.1f} p50={r['p50']:.0f}ms "
              f"p95={r['p95']:.0f}ms p99={r['p99']:.0f}ms error={r['error']}", flush=True)

    def med(k):
        return statistics.median(x[k] for x in hasil)

    print(f"MEDIAN  : rps={med('rps'):.1f} p50={med('p50'):.0f}ms "
          f"p95={med('p95'):.0f}ms p99={med('p99'):.0f}ms error={med('error'):.0f}")
    rps = [x["rps"] for x in hasil]
    print(f"SEBARAN : rps min={min(rps):.1f} maks={max(rps):.1f}")


if __name__ == "__main__":
    main()
