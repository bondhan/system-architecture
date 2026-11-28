"""Konsumen Kafka dalam sebuah consumer group.

Contoh:
  python konsumen.py --grup gudang --jumlah 3              3 konsumen dalam satu grup berbagi partisi
  python konsumen.py --grup gudang --berhenti 1:3           konsumen #1 berhenti setelah 3 detik (rebalancing)
  python konsumen.py --grup gudang --crash-setelah 50       proses mati mendadak setelah 50 event
  python konsumen.py --grup gudang --mode at-most-once      commit offset SEBELUM memproses
  python konsumen.py --grup gudang --idempoten              lewati event yang sudah pernah diproses
Pemrosesan = mencatat event ke Redis (diproses:<grup> dan urutan per pelanggan).
"""
import argparse
import collections
import json
import os
import threading
import time

from confluent_kafka import Consumer

from umum import KAFKA, TOPIK, r

hitung, kunci = {"total": 0}, threading.Lock()


def jalan(no, a, laporan):
    c = Consumer({"bootstrap.servers": KAFKA, "group.id": a.grup, "auto.offset.reset": "earliest",
                  "enable.auto.commit": False, "client.id": f"konsumen-{no}",
                  # anggota yang tidak memberi kabar 6 detik dianggap mati, partisinya dibagi ulang
                  "session.timeout.ms": 6000, "heartbeat.interval.ms": 2000})
    partisi = set()
    c.subscribe([TOPIK], on_assign=lambda _, ps: partisi.update(p.partition for p in ps),
                on_revoke=lambda _, ps: partisi.difference_update(p.partition for p in ps))
    berhenti = time.monotonic() + (a.berhenti_pada.get(no) or a.durasi)
    diproses, sejak_commit, terakhir = 0, 0, {}
    while time.monotonic() < berhenti:
        m = c.poll(0.5)
        if m is None or m.error():
            continue
        e = json.loads(m.value())
        if a.mode == "at-most-once":
            c.commit(message=m, asynchronous=False)  # offset dicatat dulu ...
        with kunci:
            hitung["total"] += 1
            jatuh = a.crash_setelah and hitung["total"] > a.crash_setelah
        if jatuh:
            catatan = ("offset event ini SUDAH di-commit" if a.mode == "at-most-once"
                       else "offset sejak commit terakhir BELUM di-commit")
            print(f"konsumen-{no}: CRASH mendadak (event #{e['id']} belum diproses; {catatan})", flush=True)
            os._exit(1)
        if not (a.idempoten and not r.set(f"selesai:{a.grup}:{e['id']}", 1, nx=True)):
            r.hincrby(f"diproses:{a.grup}", e["id"], 1)  # ... lalu diproses (atau sebaliknya)
            if terakhir.get(e["pelanggan"], 0) > e["urut"]:
                r.incr(f"tak_urut:{a.grup}")
            terakhir[e["pelanggan"]] = e["urut"]
        diproses += 1
        sejak_commit += 1
        if a.mode == "at-least-once" and sejak_commit >= 20:
            c.commit(asynchronous=False)  # commit per 20 event: crash di antaranya = diproses ulang
            sejak_commit = 0
    if a.mode == "at-least-once":
        c.commit(asynchronous=False) if sejak_commit else None
    laporan[no] = (diproses, sorted(partisi))
    c.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grup", default="gudang")
    ap.add_argument("--jumlah", type=int, default=1)
    ap.add_argument("--durasi", type=float, default=12)
    ap.add_argument("--berhenti", default="", help="mis. 1:3 = konsumen #1 berhenti setelah 3 detik")
    ap.add_argument("--crash-setelah", type=int, default=0)
    ap.add_argument("--mode", choices=["at-least-once", "at-most-once"], default="at-least-once")
    ap.add_argument("--idempoten", action="store_true")
    a = ap.parse_args()
    a.berhenti_pada = {int(x.split(":")[0]): float(x.split(":")[1]) for x in a.berhenti.split(",") if x}
    laporan = {}
    th = [threading.Thread(target=jalan, args=(i, a, laporan)) for i in range(a.jumlah)]
    [t.start() for t in th]
    [t.join() for t in th]
    for no in sorted(laporan):
        n, ps = laporan[no]
        print(f"konsumen-{no}: memproses {n:4d} event; partisi terakhir yang dipegang: {ps}")


if __name__ == "__main__":
    main()
