"""Presigned URL punya umur. Ambil URL berumur 10 detik, pakai segera, lalu pakai lagi setelah 12 detik.

Contoh: python kedaluwarsa.py --nama sepatu.jpg
"""
import argparse
import json
import time
import urllib.error
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--nama", default="sepatu.jpg")
a = ap.parse_args()
print("tanpa tanda tangan:", end=" ")
try:
    urllib.request.urlopen(f"http://objek:8333/produk/{a.nama}", timeout=5)
    print("BERHASIL (bucket terbuka untuk umum!)")
except urllib.error.HTTPError as e:
    print(f"ditolak {e.code} (bucket privat)")
url = json.loads(urllib.request.urlopen(f"http://origin:8080/url-lihat?nama={a.nama}", timeout=5).read())["url"]
print("dengan presigned URL, segera:", urllib.request.urlopen(url, timeout=5).status)
time.sleep(12)
try:
    urllib.request.urlopen(url, timeout=5)
    print("setelah 12 detik: masih bisa (tidak seharusnya)")
except urllib.error.HTTPError as e:
    print(f"setelah 12 detik: ditolak {e.code} (URL sudah kedaluwarsa)")
