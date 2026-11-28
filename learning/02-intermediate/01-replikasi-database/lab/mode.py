"""Ubah mode replikasi di primary tanpa restart.

Contoh: python mode.py sinkron    (COMMIT menunggu replika menerima dan menulis WAL ke disk)
        python mode.py asinkron   (COMMIT tidak menunggu replika)
"""
import sys

from db import sambung

nilai = "replika" if sys.argv[1] == "sinkron" else ""
with sambung("primary") as c:
    c.execute(f"ALTER SYSTEM SET synchronous_standby_names = '{nilai}'")
    c.execute("SELECT pg_reload_conf()")
print(f"mode replikasi: {'SINKRON' if nilai else 'ASINKRON'}")
