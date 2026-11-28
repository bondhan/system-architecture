"""Cache terdistribusi sungguhan di beberapa Redis: isi, ubah jumlah node, lalu hitung miss.

Contoh: python cache_uji.py --strategi cincin --aksi tambah
  --strategi mod|cincin   cara klien memilih node
  --aksi tambah|hapus     tambah redis4, atau hapus redis2
"""
import argparse

import redis

from cincin import Cincin, ModN

AWAL = ["redis1", "redis2", "redis3"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategi", choices=["mod", "cincin"], default="cincin")
    ap.add_argument("--aksi", choices=["tambah", "hapus"], default="tambah")
    ap.add_argument("--kunci", type=int, default=20_000)
    a = ap.parse_args()
    klien = {n: redis.Redis(host=n) for n in AWAL + ["redis4"]}
    for k in klien.values():
        k.flushall()
    buat = (lambda: Cincin(AWAL, 100)) if a.strategi == "cincin" else (lambda: ModN(AWAL))
    peta = buat()
    pipa = {n: k.pipeline() for n, k in klien.items()}
    for i in range(a.kunci):
        pipa[peta.node_untuk(f"produk:{i}")].set(f"produk:{i}", "isi")
    for p in pipa.values():
        p.execute()
    isi = {n: klien[n].dbsize() for n in AWAL}
    if a.aksi == "tambah":
        peta.tambah("redis4")
    else:
        peta.hapus("redis2")
        klien["redis2"].flushall()  # anggap node itu mati beserta isinya
    miss = sum(not klien[peta.node_untuk(f"produk:{i}")].exists(f"produk:{i}") for i in range(a.kunci))
    print(f"strategi={a.strategi:6s} aksi={a.aksi:6s} isi awal per node={isi} → "
          f"miss setelah perubahan: {miss:,}/{a.kunci:,} ({100 * miss / a.kunci:.1f}%)")


if __name__ == "__main__":
    main()
