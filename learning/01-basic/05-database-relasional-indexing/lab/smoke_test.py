"""Smoke test lab B05 (dipakai `make test`, BL-16): isi 10 ribu baris, cek index dipakai."""
import subprocess
import sys

from db import sambung

subprocess.run([sys.executable, "isi.py", "--baris", "10000"], check=True)
subprocess.run([sys.executable, "index.py", "pasang"], check=True, capture_output=True)
with sambung() as c:
    n = c.execute("SELECT count(*) FROM pelanggan").fetchone()[0]
    assert n == 10000, n
    plan = "\n".join(r[0] for r in c.execute(
        "EXPLAIN SELECT * FROM pelanggan WHERE email = 'pelanggan500@contoh.id'").fetchall())
    assert "idx_pelanggan_email" in plan, plan
print("smoke test LULUS")
