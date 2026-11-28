"""Smoke test lab I03 (dipakai `make test`, BL-16)."""
import redis

from cincin import Cincin

c = Cincin(["redis1", "redis2", "redis3"], 100)
assert c.node_untuk("produk:1") == Cincin(["redis1", "redis2", "redis3"], 100).node_untuk("produk:1")  # stabil
for n in ("redis1", "redis2", "redis3", "redis4"):
    assert redis.Redis(host=n).ping()
print("smoke test LULUS")
