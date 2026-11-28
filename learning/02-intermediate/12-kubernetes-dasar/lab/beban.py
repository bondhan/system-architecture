"""Pengamat trafik: kirim 20 request/detik ke Service "toko", cetak ringkasan setiap detik.

Dijalankan sebagai pod di dalam cluster (k8s/beban.yaml); lihat hasilnya dengan: kubectl logs -f beban
"""
import collections
import json
import os
import time
import urllib.request

URL = os.environ.get("TARGET", "http://toko/")
while True:
    hasil, versi, pod, mulai = collections.Counter(), collections.Counter(), set(), time.time()
    while time.time() - mulai < 1:
        try:
            d = json.loads(urllib.request.urlopen(URL, timeout=1).read())
            hasil["ok"] += 1
            versi[d["versi"]] += 1
            pod.add(d["pod"][-5:])
        except Exception:
            hasil["gagal"] += 1
        time.sleep(0.05)
    print(f"{time.strftime('%H:%M:%S')} ok={hasil['ok']:2d} gagal={hasil['gagal']:2d} versi={dict(versi)} pod={sorted(pod)}",
          flush=True)
