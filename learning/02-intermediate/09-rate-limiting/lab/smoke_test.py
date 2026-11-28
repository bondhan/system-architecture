"""Smoke test lab I09 (dipakai `make test`, BL-16): 30 request serentak, hanya 10 yang boleh lolos."""
import subprocess
import sys
import time

time.sleep(1.1)
out = subprocess.run([sys.executable, "uji.py", "--pola", "ledakan", "--jumlah", "30"], capture_output=True, text=True, check=True).stdout
assert "diizinkan 10," in out, out
print("smoke test LULUS")
