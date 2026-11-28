"""Tampilkan isi antrean (RabbitMQ) dan laporan penyedia email.

Contoh:
  python status.py              tampilkan keadaan sekarang
  python status.py --tunggu     tunggu sampai antrean email kosong (maks. 120 s), lalu tampilkan
  python status.py --reset      kosongkan kedua antrean dan hitungan penyedia (sebelum skenario baru)
  python status.py --putar-ulang-dlq   pindahkan semua pesan di email.dlq kembali ke antrean email
"""
import base64
import json
import os
import sys
import time
import urllib.request

auth = base64.b64encode(f"{os.environ.get('RABBIT_USER', 'lab')}:{os.environ.get('RABBIT_PASS', 'lab')}".encode()).decode()
API = "http://rabbitmq:15672/api/queues/%2F/"


def panggil(url, method="GET"):
    req = urllib.request.Request(url, method=method, headers={"Authorization": f"Basic {auth}"})
    with urllib.request.urlopen(req, timeout=5) as r:
        isi = r.read()
        return json.loads(isi) if isi else {}


def antrean(nama):
    q = panggil(API + nama)
    return q.get("messages", 0), q.get("messages_unacknowledged", 0), q.get("consumers", 0)


def laporan(reset=False):
    with urllib.request.urlopen("http://penyedia:8090/" + ("reset" if reset else "laporan"), timeout=5) as r:
        return json.loads(r.read())


def main():
    if "--reset" in sys.argv:
        for q in ("email", "email.dlq"):
            panggil(API + q + "/contents", method="DELETE")
        laporan(reset=True)
        print("antrean dikosongkan, hitungan penyedia direset")
        return
    if "--putar-ulang-dlq" in sys.argv:
        import pika
        from antrean import sambung
        ch, n = sambung().channel(), 0
        while True:
            m, _, body = ch.basic_get("email.dlq")
            if m is None:
                break
            ch.basic_publish("", "email", body, pika.BasicProperties(delivery_mode=2))
            ch.basic_ack(m.delivery_tag)
            n += 1
        print(f"{n} pesan dipindahkan dari email.dlq ke email")
        return
    if "--tunggu" in sys.argv:
        # Statistik di halaman manajemen diperbarui tiap ±5 detik, jadi tunggu sampai
        # antrean kosong DAN tidak ada yang sedang diproses, tiga kali berturut-turut.
        t0, kosong = time.monotonic(), 0
        while time.monotonic() - t0 < 180 and kosong < 3:
            time.sleep(3)
            n, unack, _ = antrean("email")
            kosong = kosong + 1 if n == 0 and unack == 0 else 0
        print(f"(menunggu {time.monotonic() - t0:.0f} s)")
    for q in ("email", "email.dlq"):
        n, unack, kons = antrean(q)
        print(f"antrean {q:10s}: {n} pesan ({unack} sedang diproses), {kons} worker")
    print(f"penyedia email    : {laporan()}")


if __name__ == "__main__":
    main()
