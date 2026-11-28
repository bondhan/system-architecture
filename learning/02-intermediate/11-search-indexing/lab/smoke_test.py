"""Smoke test lab I11 (dipakai `make test`, BL-16)."""
import subprocess
import sys

subprocess.run([sys.executable, "muat.py", "--produk", "2000"], check=True, capture_output=True)
out = subprocess.run([sys.executable, "cari.py", "sepatu lari"], capture_output=True, text=True, check=True).stdout
assert out.count(" hasil ") == 3, out
print("smoke test LULUS")
