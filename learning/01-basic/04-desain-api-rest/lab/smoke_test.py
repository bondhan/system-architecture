"""Smoke test lab B04 (dipakai `make test`, BL-16)."""
import json
import os
import urllib.error
import urllib.request

BASE = os.environ.get("TARGET_URL", "http://api:8000")


def kirim(method, path, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


s, p = kirim("POST", "/v1/pesanan", {"barang": "telur", "total": 29000})
assert s == 201, (s, p)
s, _ = kirim("POST", "/v1/pesanan", {"barang": "", "total": -1})
assert s == 422, s  # validasi input
h = {"Idempotency-Key": "smoke-1"}
s1, b1 = kirim("POST", "/v1/pembayaran", {"pesanan_id": p["id"], "jumlah": 29000}, h)
s2, b2 = kirim("POST", "/v1/pembayaran", {"pesanan_id": p["id"], "jumlah": 29000}, h)
assert s1 == 201 and b1 == b2, (b1, b2)
s3, _ = kirim("POST", "/v1/pembayaran", {"pesanan_id": p["id"], "jumlah": 1}, h)
assert s3 == 422, s3  # kunci sama, isi berbeda
s, cek = kirim("GET", f"/v1/pesanan/{p['id']}")
assert cek["jumlah_pembayaran"] == 1, cek
s, _ = kirim("GET", "/v1/pesanan/999999")
assert s == 404
print("smoke test LULUS")
