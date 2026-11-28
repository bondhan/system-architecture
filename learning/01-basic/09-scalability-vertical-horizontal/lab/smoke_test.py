"""Smoke test lab B09 (dipakai `make test`, BL-16)."""
import os
import subprocess
import sys
import urllib.request

BASE = os.environ.get("TARGET_URL", "http://lb")
with urllib.request.urlopen(BASE + "/halaman", timeout=10) as r:
    assert r.status == 200
out = subprocess.run([sys.executable, "ketersediaan.py", "seri", "99.9", "99.9"],
                     capture_output=True, text=True, check=True).stdout
assert "99.8001%" in out, out
print("smoke test LULUS")
