"""Terbitkan event "pesanan dibuat" ke topik Kafka, dengan kunci = pelanggan.

Contoh: python produsen.py --pesanan 300
"""
import argparse
import json

from confluent_kafka import Producer
from confluent_kafka.admin import AdminClient, NewTopic

from umum import KAFKA, TOPIK, r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pesanan", type=int, default=300)
    a = ap.parse_args()
    admin = AdminClient({"bootstrap.servers": KAFKA})
    if TOPIK not in admin.list_topics(timeout=10).topics:
        admin.create_topics([NewTopic(TOPIK, num_partitions=3, replication_factor=1)])[TOPIK].result()
        print(f"topik '{TOPIK}' dibuat dengan 3 partisi")
    # enable.idempotence: broker membuang duplikat akibat producer mengirim ulang (bukan exactly-once end-to-end)
    p = Producer({"bootstrap.servers": KAFKA, "enable.idempotence": True, "linger.ms": 5})
    awal = int(r.get("diproduksi") or 0)
    for i in range(awal + 1, awal + a.pesanan + 1):
        pelanggan = f"p{i % 10}"
        urut = r.incr(f"urut:{pelanggan}")
        p.produce(TOPIK, key=pelanggan, value=json.dumps({"id": i, "pelanggan": pelanggan, "urut": urut}))
    p.flush(30)
    r.set("diproduksi", awal + a.pesanan)
    print(f"{a.pesanan} event diterbitkan (total {awal + a.pesanan}); kunci = pelanggan p0..p9")


if __name__ == "__main__":
    main()
