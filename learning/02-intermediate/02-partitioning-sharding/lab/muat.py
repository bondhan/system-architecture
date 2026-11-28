"""Muat pesanan ke shard dan tampilkan sebarannya.

Contoh: python muat.py --strategi hash --pesanan 30000
3.000 pelanggan; pelanggan #1 adalah "Toko Grosir" yang memesan sangat banyak (hot key).
"""
import argparse
import collections
import random

from shard import SHARD, semua, shard_untuk


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategi", choices=["hash", "range"], default="hash")
    ap.add_argument("--pesanan", type=int, default=30000)
    ap.add_argument("--grosir-persen", type=float, default=20, help="porsi pesanan milik pelanggan #1")
    a = ap.parse_args()
    koneksi = semua()
    for c in koneksi:
        c.execute("DROP TABLE IF EXISTS pesanan; CREATE TABLE pesanan (id bigint PRIMARY KEY, "
                  "pelanggan_id int NOT NULL, total int NOT NULL, hari date NOT NULL)")
        c.execute("CREATE INDEX ON pesanan (pelanggan_id)")
    rnd, baris = random.Random(1), collections.defaultdict(list)
    for i in range(1, a.pesanan + 1):
        pid = 1 if rnd.random() * 100 < a.grosir_persen else rnd.randint(2, 3000)
        baris[shard_untuk(pid, strategi=a.strategi)].append((i, pid, rnd.randint(10_000, 500_000), f"2025-06-{rnd.randint(1, 30):02d}"))
    for s, isi in baris.items():
        with koneksi[s].cursor() as cur:
            cur.executemany("INSERT INTO pesanan VALUES (%s, %s, %s, %s)", isi)
    print(f"strategi={a.strategi}, {a.pesanan:,} pesanan, pelanggan #1 memegang {a.grosir_persen:.0f}%")
    for s in range(len(SHARD)):
        n = koneksi[s].execute("SELECT count(*) FROM pesanan").fetchone()[0]
        tanda = "  ← shard tempat pelanggan #1" if s == shard_untuk(1, strategi=a.strategi) else ""
        print(f"  {SHARD[s]}: {n:6,} pesanan ({100 * n / a.pesanan:4.1f}%) {'█' * int(50 * n / a.pesanan)}{tanda}")


if __name__ == "__main__":
    main()
