"""Ringkasan hasil pemrosesan sebuah grup: hilang, ganda, tidak berurutan, dan lag per partisi.

Contoh: python laporan.py --grup gudang
"""
import argparse

from confluent_kafka import Consumer, TopicPartition

from umum import KAFKA, TOPIK, r

ap = argparse.ArgumentParser()
ap.add_argument("--grup", default="gudang")
ap.add_argument("--reset", action="store_true", help="hapus catatan pemrosesan grup ini di Redis")
a = ap.parse_args()
if a.reset:
    for k in r.scan_iter(f"*:{a.grup}*"):
        r.delete(k)
    print(f"catatan grup {a.grup} dihapus")
    raise SystemExit
produksi = int(r.get("diproduksi") or 0)
d = {int(k): int(v) for k, v in r.hgetall(f"diproses:{a.grup}").items()}
ganda = sum(1 for v in d.values() if v > 1)
hilang = produksi - len(d)
print(f"grup={a.grup}: diterbitkan {produksi}, diproses unik {len(d)}, HILANG {hilang}, "
      f"diproses GANDA {ganda}, salah urut per pelanggan {int(r.get(f'tak_urut:{a.grup}') or 0)}")
c = Consumer({"bootstrap.servers": KAFKA, "group.id": a.grup})
for tp in c.committed([TopicPartition(TOPIK, p) for p in range(3)], timeout=10):
    lo, hi = c.get_watermark_offsets(tp, timeout=10)
    pos = tp.offset if tp.offset >= 0 else lo
    print(f"  partisi {tp.partition}: offset akhir {hi}, offset grup {pos}, lag {hi - pos}")
c.close()
