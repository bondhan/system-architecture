"""Load test lewat load balancer. Melaporkan sebaran per instance, latency, dan error per detik.

Contoh: python beban.py --klien 30 --durasi 10
"""
import argparse
import collections
import os
import threading
import time
import urllib.request

BASE = os.environ.get("TARGET_URL", "http://lb")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--klien", type=int, default=30)
    ap.add_argument("--durasi", type=float, default=10)
    a = ap.parse_args()
    lat, per_inst = [], collections.Counter()
    err_detik, ok_detik = collections.Counter(), collections.Counter()
    lock = threading.Lock()
    t0 = time.monotonic()
    berhenti = t0 + a.durasi

    def pekerja():
        while time.monotonic() < berhenti:
            t = time.monotonic()
            detik = int(t - t0)
            try:
                with urllib.request.urlopen(BASE + "/halaman", timeout=5) as r:
                    r.read()
                    inst = r.headers.get("X-Instance", "?")
                with lock:
                    lat.append((time.monotonic() - t) * 1000)
                    per_inst[inst] += 1
                    ok_detik[detik] += 1
            except Exception:
                with lock:
                    err_detik[detik] += 1
                time.sleep(0.05)

    th = [threading.Thread(target=pekerja) for _ in range(a.klien)]
    [t.start() for t in th]
    [t.join() for t in th]
    lama = time.monotonic() - t0
    lat.sort()
    q = lambda p: lat[min(len(lat) - 1, int(len(lat) * p))] if lat else float("nan")
    total = sum(per_inst.values())
    print("error per detik :", " ".join(f"{err_detik.get(d, 0)}" for d in range(int(a.durasi))))
    print("sebaran         :", ", ".join(f"{k} {100 * v / total:.0f}%" for k, v in sorted(per_inst.items())))
    print(f"ringkasan       : rps={total / lama:.0f} p50={q(.5):.0f}ms p95={q(.95):.0f}ms "
          f"p99={q(.99):.0f}ms error={sum(err_detik.values())}")


if __name__ == "__main__":
    main()
