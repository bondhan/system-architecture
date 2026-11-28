"""Smoke test lab B08 (dipakai `make test`, BL-16): request lewat LB tersebar ke tiga instance."""
import os
import urllib.request

BASE = os.environ.get("TARGET_URL", "http://lb")
dilihat = set()
for _ in range(30):
    with urllib.request.urlopen(BASE + "/halaman", timeout=5) as r:
        dilihat.add(r.headers["X-Instance"])
assert dilihat == {"app1", "app2", "app3"}, dilihat
print("smoke test LULUS")
