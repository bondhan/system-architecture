"""Smoke test lab I06 (dipakai `make test`, BL-16)."""
import subprocess
import sys

for t in ("monolit", "micro"):
    out = subprocess.run([sys.executable, "beban.py", "--target", t, "--checkout", "20"],
                         capture_output=True, text=True, check=True).stdout
    assert "KONSISTEN" in out and "TIDAK" not in out, out
print("smoke test LULUS")
