"""Smoke test lab I13 (dipakai `make test`, BL-16)."""
import subprocess
import sys

out = subprocess.run([sys.executable, "uji_chat.py"], capture_output=True, text=True, check=True).stdout
assert "menerima 20" in out, out
print("smoke test LULUS")
