"""Smoke test lab B03 (dipakai `make test`, BL-16)."""
import json
import os
import urllib.request

BASE = os.environ.get("TARGET_URL", "http://lb")
with urllib.request.urlopen(BASE + "/health", timeout=5) as r:
    assert r.status == 200 and json.loads(r.read())["status"] == "ok"
req = urllib.request.Request(BASE + "/keranjang/tambah?barang=telur", method="POST")
with urllib.request.urlopen(req, timeout=5) as r:
    body = json.loads(r.read())
    assert body["isi"] == ["telur"], body
    assert "sid=" in r.headers.get("Set-Cookie", ""), r.headers
print("smoke test LULUS")
