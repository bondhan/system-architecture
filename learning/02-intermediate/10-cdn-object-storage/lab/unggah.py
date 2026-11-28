"""Unggah gambar langsung ke object storage memakai presigned URL (server aplikasi tidak menyentuh isi berkas).

Contoh: python unggah.py --nama sepatu.jpg --kb 500
"""
import argparse
import json
import os
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--nama", default="sepatu.jpg")
ap.add_argument("--kb", type=int, default=500)
a = ap.parse_args()
url = json.loads(urllib.request.urlopen(f"http://origin:8080/url-unggah?nama={a.nama}", timeout=5).read())["url"]
print("presigned URL (dipotong):", url[:90] + "...")
data = os.urandom(a.kb * 1024)
urllib.request.urlopen(urllib.request.Request(url, data=data, method="PUT"), timeout=30).read()
print(f"{a.kb} KB diunggah langsung ke object storage sebagai '{a.nama}'")
