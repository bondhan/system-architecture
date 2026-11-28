"""Smoke test lab I10 (dipakai `make test`, BL-16)."""
import subprocess
import sys
import urllib.request

subprocess.run([sys.executable, "unggah.py", "--nama", "smoke.jpg", "--kb", "10"], check=True, capture_output=True)
for _ in range(2):
    with urllib.request.urlopen("http://edge/gambar/smoke.jpg", timeout=10) as r:
        status = r.headers.get("X-Cache-Status")
        assert len(r.read()) == 10 * 1024
assert status == "HIT", status
print("smoke test LULUS")
