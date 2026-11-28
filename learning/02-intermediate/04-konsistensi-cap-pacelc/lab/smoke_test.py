"""Smoke test lab I04 (dipakai `make test`, BL-16)."""
import subprocess
import sys

out = subprocess.run([sys.executable, "stok.py", "--strategi", "atomik", "--pembeli", "20", "--stok", "5"],
                     capture_output=True, text=True, check=True).stdout
assert "kelebihan jual   0" in out, out
print("smoke test LULUS")
