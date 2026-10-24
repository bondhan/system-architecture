"""Smoke test lab B01 (dipakai `make test`, BL-16)."""
import json
import os
import sys
import urllib.request

BASE = os.environ.get("TARGET_URL", "http://localhost:8080")


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=5) as r:
        return r.status, json.loads(r.read())


status, body = get("/health")
assert status == 200 and body["status"] == "ok", body

status, body = get("/produk")
assert status == 200 and isinstance(body, list) and len(body) > 0, body

status, body = get("/stats")
assert status == 200 and body["total_request_produk"] >= 1, body

print("smoke test LULUS")
sys.exit(0)
