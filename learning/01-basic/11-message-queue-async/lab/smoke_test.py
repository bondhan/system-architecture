"""Smoke test lab B11 (dipakai `make test`, BL-16): satu checkout async, email harus sampai."""
import json
import time
import urllib.request

with urllib.request.urlopen(urllib.request.Request("http://api:8080/checkout", method="POST"), timeout=10) as r:
    assert r.status in (201, 202), r.status
for _ in range(30):
    with urllib.request.urlopen("http://penyedia:8090/laporan", timeout=5) as r:
        if json.loads(r.read())["email_terkirim"] >= 1:
            print("smoke test LULUS")
            break
    time.sleep(0.5)
else:
    raise SystemExit("email tidak pernah terkirim")
