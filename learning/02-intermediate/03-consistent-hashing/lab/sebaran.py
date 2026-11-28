"""Ukur kerataan sebaran dan jumlah kunci yang pindah, tanpa Redis.

Contoh: python sebaran.py
"""
import collections
import statistics

from cincin import Cincin, ModN

KUNCI = [f"produk:{i}" for i in range(100_000)]
NODE = ["redis1", "redis2", "redis3"]


def sebaran(peta):
    c = collections.Counter(peta.node_untuk(k) for k in KUNCI)
    nilai = [c[n] for n in sorted(c)]
    rata = statistics.mean(nilai)
    return nilai, 100 * max(nilai) / rata - 100


def pindah(sebelum, sesudah):
    return 100 * sum(sebelum.node_untuk(k) != sesudah.node_untuk(k) for k in KUNCI) / len(KUNCI)


print("Kerataan sebaran 100.000 kunci ke 3 node (beban node terberat dibanding rata-rata):")
for v in (1, 10, 100, 500):
    nilai, lebih = sebaran(Cincin(NODE, vnode=v))
    print(f"  cincin, {v:3d} vnode/node : {nilai}  → node terberat +{lebih:.0f}% di atas rata-rata")
nilai, lebih = sebaran(ModN(NODE))
print(f"  mod N             : {nilai}  → +{lebih:.0f}%")

print("\nKunci yang pindah saat node ke-4 ditambahkan (ideal: 25%):")
for nama, buat in (("mod N", lambda: ModN(NODE)), ("cincin 100 vnode", lambda: Cincin(NODE, 100))):
    a, b = buat(), buat()
    b.tambah("redis4")
    print(f"  {nama:17s}: {pindah(a, b):.1f}%")
print("\nKunci yang pindah saat redis2 dihapus dari 3 node (ideal: 33%, hanya milik redis2):")
for nama, buat in (("mod N", lambda: ModN(NODE)), ("cincin 100 vnode", lambda: Cincin(NODE, 100))):
    a, b = buat(), buat()
    b.hapus("redis2")
    print(f"  {nama:17s}: {pindah(a, b):.1f}%")
