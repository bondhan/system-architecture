"""Smoke test lab I08 (dipakai `make test`, BL-16)."""
import json
import urllib.request

assert json.loads(urllib.request.urlopen("http://a:8080/produk", timeout=5).read())["harga"] == 10000
assert urllib.request.urlopen("http://a:8080/ringan", timeout=5).status == 200
print("smoke test LULUS")
