"""Smoke test lab I02 (dipakai `make test`, BL-16)."""
import subprocess
import sys

out = subprocess.run([sys.executable, "muat.py", "--pesanan", "3000"], capture_output=True, text=True, check=True).stdout
assert out.count("pesanan (") == 3, out
subprocess.run([sys.executable, "query.py"], capture_output=True, check=True)
print("smoke test LULUS")
