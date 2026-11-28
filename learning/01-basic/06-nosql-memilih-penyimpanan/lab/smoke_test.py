"""Smoke test lab B06 (dipakai `make test`, BL-16)."""
import subprocess
import sys

from toko import mongo, pg, rds

assert pg().execute("SELECT 1").fetchone()[0] == 1
assert mongo().command("ping")["ok"] == 1
assert rds().ping()
out = subprocess.run([sys.executable, "banding.py", "--pengguna", "300", "--op", "20", "--ulang", "1"],
                     check=True, capture_output=True, text=True).stdout
assert out.count("median") == 9, out
print("smoke test LULUS")
