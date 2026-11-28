"""Ambil gambar berkali-kali lewat CDN (edge) dan langsung dari origin; bandingkan latency dan beban origin.

Contoh: python ukur.py --nama sepatu.jpg --ulang 20
"""
import argparse
import json
import statistics
import time
import urllib.request


def ambil(url):
    t = time.perf_counter()
    with urllib.request.urlopen(url, timeout=10) as r:
        r.read()
        status = r.headers.get("X-Cache-Status", "-")
    return (time.perf_counter() - t) * 1000, status


def origin_hits():
    return json.loads(urllib.request.urlopen("http://origin:8080/stats", timeout=5).read())["request_ke_origin"]


ap = argparse.ArgumentParser()
ap.add_argument("--nama", default="sepatu.jpg")
ap.add_argument("--ulang", type=int, default=20)
a = ap.parse_args()
awal = origin_hits()
pertama = ambil(f"http://edge/gambar/{a.nama}")
lain = [ambil(f"http://edge/gambar/{a.nama}") for _ in range(a.ulang)]
lewat_edge = origin_hits() - awal
print(f"lewat edge, request pertama : {pertama[0]:6.1f} ms  ({pertama[1]})")
print(f"lewat edge, {a.ulang} request berikut: median {statistics.median(x[0] for x in lain):6.1f} ms  "
      f"(status: {', '.join(sorted(set(x[1] for x in lain)))})")
print(f"request yang sampai ke origin lewat edge: {lewat_edge} dari {a.ulang + 1}")
jauh = [ambil(f"http://toxiproxy:9080/gambar/{a.nama}")[0] for _ in range(5)]
print(f"langsung ke origin yang jauh (RTT 150 ms), tanpa cache: median {statistics.median(jauh):6.1f} ms")
