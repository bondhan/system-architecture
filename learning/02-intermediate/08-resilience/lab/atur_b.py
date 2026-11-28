"""Ubah perilaku service B. Contoh: python atur_b.py --lambat 2000 --gagal 0"""
import argparse
import json
import urllib.request

ap = argparse.ArgumentParser()
ap.add_argument("--lambat", type=int, default=10)
ap.add_argument("--gagal", type=float, default=0)
a = ap.parse_args()
req = urllib.request.Request("http://b:8081/atur", method="POST",
                             data=json.dumps({"lambat_ms": a.lambat, "gagal_persen": a.gagal}).encode())
print("B sekarang:", urllib.request.urlopen(req, timeout=5).read().decode())
