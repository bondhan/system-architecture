"""Smoke test lab B12 (dipakai `make test`, BL-16)."""
import json
import urllib.error
import urllib.request


class TanpaIkut(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


req = urllib.request.Request("http://lb/v1/tautan", method="POST", headers={"Content-Type": "application/json"},
                             data=json.dumps({"url": "https://contoh.id/halo"}).encode())
with urllib.request.urlopen(req, timeout=5) as r:
    kode = json.loads(r.read())["kode"]
try:
    urllib.request.build_opener(TanpaIkut).open(f"http://lb/{kode}", timeout=5)
    raise SystemExit("seharusnya 302")
except urllib.error.HTTPError as e:
    assert e.code == 302 and e.headers["Location"] == "https://contoh.id/halo", (e.code, e.headers)
bad = urllib.request.Request("http://lb/v1/tautan", method="POST", headers={"Content-Type": "application/json"},
                             data=json.dumps({"url": "javascript:alert(1)"}).encode())
try:
    urllib.request.urlopen(bad, timeout=5)
    raise SystemExit("url berbahaya seharusnya ditolak")
except urllib.error.HTTPError as e:
    assert e.code == 422, e.code
with urllib.request.urlopen("http://app1:9100/metrics", timeout=5) as r:
    assert b"http_requests_total" in r.read()
print("smoke test LULUS")
