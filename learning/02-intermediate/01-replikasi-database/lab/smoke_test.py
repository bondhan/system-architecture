"""Smoke test lab I01 (dipakai `make test`, BL-16): tulis di primary harus muncul di replika."""
import time

from db import sambung

p, r = sambung("primary"), sambung("replika")
assert not p.execute("SELECT pg_is_in_recovery()").fetchone()[0]
assert r.execute("SELECT pg_is_in_recovery()").fetchone()[0]
rid = p.execute("INSERT INTO catatan (isi) VALUES ('smoke') RETURNING id").fetchone()[0]
for _ in range(50):
    if r.execute("SELECT 1 FROM catatan WHERE id = %s", (rid,)).fetchone():
        print("smoke test LULUS")
        break
    time.sleep(0.1)
else:
    raise SystemExit("data tidak sampai ke replika")
