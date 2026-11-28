"""Berapa persen kunci harus pindah shard saat jumlah shard berubah? (tanpa database)

Contoh: python reshard.py --dari 3 --ke 4
"""
import argparse

from shard import h

ap = argparse.ArgumentParser()
ap.add_argument("--dari", type=int, default=3)
ap.add_argument("--ke", type=int, default=4)
ap.add_argument("--kunci", type=int, default=100_000)
a = ap.parse_args()
pindah = sum(h(k) % a.dari != h(k) % a.ke for k in range(a.kunci))
print(f"hash mod N, {a.dari} → {a.ke} shard: {100 * pindah / a.kunci:.1f}% kunci pindah "
      f"(minimum yang diperlukan: {100 * abs(a.ke - a.dari) / max(a.ke, a.dari):.1f}%)")
LOGIS = 120
pindah = sum((h(k) % LOGIS) % a.dari != (h(k) % LOGIS) % a.ke for k in range(a.kunci))
peta_lama = {s: s % a.dari for s in range(LOGIS)}
peta_baru = dict(peta_lama)
# pindahkan sebagian shard logis ke server baru secukupnya, sisanya tetap di tempat
target = LOGIS // a.ke
for baru in range(a.dari, a.ke):
    for s in [s for s in range(LOGIS) if list(peta_baru.values()).count(peta_baru[s]) > target][:target]:
        peta_baru[s] = baru
pindah2 = sum(peta_lama[h(k) % LOGIS] != peta_baru[h(k) % LOGIS] for k in range(a.kunci))
print(f"{LOGIS} shard logis dipetakan ke server, {a.dari} → {a.ke} server: {100 * pindah2 / a.kunci:.1f}% kunci pindah")
