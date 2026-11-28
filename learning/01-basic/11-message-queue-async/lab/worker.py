"""Worker pengirim email untuk lab B11.

Ack hanya SETELAH email terkirim (at-least-once). Gagal -> coba lagi sampai MAKS_PERCOBAAN,
setelah itu pesan ditolak dan masuk dead-letter queue.
CRASH_SETELAH=N : proses mati mendadak setelah mengirim email ke-N, SEBELUM ack (simulasi crash)
IDEMPOTEN=ya    : catat pesanan yang emailnya sudah terkirim di Redis, lewati kalau datang lagi
"""
import json
import os
import socket
import urllib.request

import pika
import redis

from antrean import MAKS_PERCOBAAN, sambung, siapkan

CRASH_SETELAH = int(os.environ.get("CRASH_SETELAH", "0"))
IDEMPOTEN = os.environ.get("IDEMPOTEN", "tidak") == "ya"
r = redis.Redis(host="redis")
terproses = 0


def kirim(pid):
    req = urllib.request.Request("http://penyedia:8090/kirim", data=json.dumps({"pesanan_id": pid}).encode(),
                                 method="POST")
    urllib.request.urlopen(req, timeout=5).read()


def tangani(ch, method, props, body):
    global terproses
    pid = json.loads(body)["pesanan_id"]
    percobaan = (props.headers or {}).get("x-percobaan", 1)
    if IDEMPOTEN and r.exists(f"terkirim:{pid}"):
        return ch.basic_ack(method.delivery_tag)  # sudah pernah terkirim: abaikan duplikat
    try:
        kirim(pid)
    except Exception:
        if percobaan < MAKS_PERCOBAAN:
            ch.basic_publish("", "email", body, pika.BasicProperties(
                delivery_mode=2, headers={"x-percobaan": percobaan + 1}))
            return ch.basic_ack(method.delivery_tag)
        return ch.basic_reject(method.delivery_tag, requeue=False)  # menyerah -> dead-letter queue
    if IDEMPOTEN:
        r.set(f"terkirim:{pid}", 1, ex=86400)
    terproses += 1
    if CRASH_SETELAH and terproses >= CRASH_SETELAH:
        print(f"{socket.gethostname()}: CRASH setelah {terproses} email, sebelum ack!", flush=True)
        os._exit(1)
    ch.basic_ack(method.delivery_tag)


if __name__ == "__main__":
    ch = sambung().channel()
    siapkan(ch)
    ch.basic_qos(prefetch_count=int(os.environ.get("PREFETCH", "10")))
    ch.basic_consume("email", tangani)
    print(f"{socket.gethostname()}: worker siap (idempoten={IDEMPOTEN}, crash_setelah={CRASH_SETELAH})", flush=True)
    ch.start_consuming()
