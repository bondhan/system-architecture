"""Smoke test lab I05 (dipakai `make test`, BL-16)."""
import subprocess
import sys

subprocess.run([sys.executable, "produsen.py", "--pesanan", "30"], check=True)
subprocess.run([sys.executable, "konsumen.py", "--grup", "smoke", "--durasi", "8"], check=True)
out = subprocess.run([sys.executable, "laporan.py", "--grup", "smoke"], capture_output=True, text=True, check=True).stdout
assert "HILANG 0" in out, out
print("smoke test LULUS")
