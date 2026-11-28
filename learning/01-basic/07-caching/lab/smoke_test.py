"""Smoke test lab B07 (dipakai `make test`, BL-16)."""
import json
import os
import urllib.request

BASE = os.environ.get("TARGET_URL", "http://app:8080")
for _ in range(2):
    with urllib.request.urlopen(BASE + "/produk/3", timeout=5) as r:
        body, asal = json.loads(r.read()), r.headers.get("X-Cache")
assert body["id"] == 3, body
assert asal in ("hit", "tanpa-cache"), asal
print("smoke test LULUS")
