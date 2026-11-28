"""Load test URL shortener: buat N tautan, lalu baca dengan pola populer 80/20.

Contoh: python beban.py --tautan 1000 --klien 20 --durasi 20
Mencetak error per detik agar dampak kerusakan terlihat.
"""
import argparse
import collections
import concurrent.futures as cf
import json
import random
import threading
import time
import urllib.error
import urllib.request

BASE = "http://lb"


class TanpaIkut(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None  # jangan ikuti 302; kita hanya mengukur layanan pemendek


buka = urllib.request.build_opener(TanpaIkut).open


def buat(i):
    req = urllib.request.Request(f"{BASE}/v1/tautan", method="POST", headers={"Content-Type": "application/json"},
                                 data=json.dumps({"url": f"https://contoh.id/produk/{i}"}).encode())
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read())["kode"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tautan", type=int, default=1000)
    ap.add_argument("--klien", type=int, default=20)
    ap.add_argument("--durasi", type=float, default=20)
    a = ap.parse_args()
    with cf.ThreadPoolExecutor(20) as ex:
        kode = list(ex.map(buat, range(a.tautan)))
    print(f"{len(kode)} tautan dibuat")
    populer = kode[: max(1, len(kode) // 50)]
    lat, err, lock = [], collections.Counter(), threading.Lock()
    t0 = time.monotonic()
    berhenti = t0 + a.durasi

    def pekerja(seed):
        rnd = random.Random(seed)
        while time.monotonic() < berhenti:
            k = rnd.choice(populer) if rnd.random() < 0.8 else rnd.choice(kode)
            t = time.monotonic()
            try:
                buka(f"{BASE}/{k}", timeout=5)
                ok = False
            except urllib.error.HTTPError as e:
                ok = e.code == 302
            except Exception:
                ok = False
            with lock:
                if ok:
                    lat.append((time.monotonic() - t) * 1000)
                else:
                    err[int(t - t0)] += 1

    th = [threading.Thread(target=pekerja, args=(i,)) for i in range(a.klien)]
    [x.start() for x in th]
    [x.join() for x in th]
    lat.sort()
    q = lambda p: lat[min(len(lat) - 1, int(len(lat) * p))] if lat else float("nan")
    print("error per detik:", " ".join(str(err.get(d, 0)) for d in range(int(a.durasi))))
    print(f"redirect: rps={len(lat) / a.durasi:.0f} p50={q(.5):.1f}ms p99={q(.99):.1f}ms error={sum(err.values())}")


if __name__ == "__main__":
    main()
