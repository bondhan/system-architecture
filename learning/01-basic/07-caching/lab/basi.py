"""Data basi: ubah harga di database, lalu baca halaman produk lagi.

Contoh: python basi.py
"""
import json
import os
import time
import urllib.request

BASE = os.environ.get("TARGET_URL", "http://app:8080")


def baca():
    with urllib.request.urlopen(f"{BASE}/produk/7", timeout=5) as r:
        return json.loads(r.read())["harga"], r.headers.get("X-Cache")


def ubah(harga):
    req = urllib.request.Request(f"{BASE}/produk/7", data=json.dumps({"harga": harga}).encode(), method="PUT",
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=5).read()


harga_baru = int(time.time()) % 100000
print("sebelum diubah :", baca())
ubah(harga_baru)
print(f"harga diubah ke {harga_baru}")
for i in range(3):
    print(f"dibaca lagi #{i + 1}:", baca())
    time.sleep(1)
