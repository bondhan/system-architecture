"""Smoke test lab B10 (dipakai `make test`, BL-16)."""
import subprocess
import sys
import urllib.request

with urllib.request.urlopen("http://layanan:8080/kerja", timeout=5) as r:
    assert r.status == 200
out = subprocess.run([sys.executable, "kalkulator.py", "skenario/toko-bu-sari.json"],
                     capture_output=True, text=True, check=True).stdout
assert "server aplikasi" in out, out
out = subprocess.run([sys.executable, "id_unik.py"], capture_output=True, text=True, check=True).stdout
assert "Snowflake" in out, out
print("smoke test LULUS")
