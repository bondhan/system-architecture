"""Bandingkan query yang memakai kunci shard dengan query yang harus menyebar ke semua shard.

Contoh: python query.py --strategi hash
"""
import argparse
import concurrent.futures as cf
import statistics
import time

from shard import SHARD, semua, shard_untuk


def ukur(f, n=50):
    hasil = []
    for _ in range(n):
        t = time.perf_counter()
        f()
        hasil.append((time.perf_counter() - t) * 1000)
    return statistics.median(hasil)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategi", choices=["hash", "range"], default="hash")
    a = ap.parse_args()
    k = semua()
    pool = cf.ThreadPoolExecutor(len(SHARD))
    pid = 1234

    def satu_shard():
        k[shard_untuk(pid, strategi=a.strategi)].execute("SELECT count(*), sum(total) FROM pesanan WHERE pelanggan_id = %s", (pid,)).fetchone()

    def sebar_berurutan():
        sum(c.execute("SELECT count(*) FROM pesanan WHERE pelanggan_id = %s", (pid,)).fetchone()[0] for c in k)

    def omzet_harian():
        """scatter-gather paralel: setiap shard menghitung sebagian, aplikasi menggabungkan."""
        bagian = pool.map(lambda c: c.execute("SELECT hari, sum(total) FROM pesanan GROUP BY hari").fetchall(), k)
        gabung = {}
        for rows in bagian:
            for hari, s in rows:
                gabung[hari] = gabung.get(hari, 0) + s
        return gabung

    def cari_id_pesanan():
        """kunci shard tidak diketahui: harus bertanya ke semua shard"""
        list(pool.map(lambda c: c.execute("SELECT * FROM pesanan WHERE id = 777").fetchone(), k))

    print(f"strategi={a.strategi}, {len(SHARD)} shard (median dari 50 kali)")
    print(f"  pesanan satu pelanggan (tahu kunci shard)      : {ukur(satu_shard):6.2f} ms  → 1 shard")
    print(f"  pesanan satu pelanggan, ditanya ke semua shard : {ukur(sebar_berurutan):6.2f} ms  → {len(SHARD)} shard berurutan")
    print(f"  cari pesanan berdasarkan id (bukan kunci shard): {ukur(cari_id_pesanan):6.2f} ms  → {len(SHARD)} shard paralel")
    print(f"  omzet per hari (scatter-gather + gabung)       : {ukur(omzet_harian, 20):6.2f} ms  → {len(SHARD)} shard paralel")


if __name__ == "__main__":
    main()
