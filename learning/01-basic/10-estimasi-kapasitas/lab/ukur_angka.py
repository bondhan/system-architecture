"""Ukur sendiri beberapa 'angka yang perlu diingat' di mesinmu (BL-15).

Contoh: python ukur_angka.py
Hasilnya orde besaran untuk mesin ini, di dalam container. Bandingkan urutannya, bukan angka pastinya.
"""
import hashlib
import os
import random
import socket
import statistics
import tempfile
import threading
import time
import urllib.request


def median_ns(fungsi, ulang):
    hasil = []
    for _ in range(ulang):
        t = time.perf_counter_ns()
        fungsi()
        hasil.append(time.perf_counter_ns() - t)
    return statistics.median(hasil)


def baris(nama, ns, catatan=""):
    for satuan, bagi in (("s", 1e9), ("ms", 1e6), ("µs", 1e3), ("ns", 1)):
        if ns >= bagi:
            print(f"  {nama:44s} {ns / bagi:9.2f} {satuan:2s}  {catatan}")
            return
    print(f"  {nama:44s} {ns:9.2f} ns  {catatan}")


def main():
    print("Hasil di mesin ini (median):")
    data = bytearray(os.urandom(64 * 1024 * 1024))
    baris("baca berurutan 1 MB dari memori", median_ns(lambda: bytes(data[:1_000_000]), 50))
    idx = [random.randrange(len(data)) for _ in range(100_000)]
    t = time.perf_counter_ns()
    s = 0
    for i in idx:
        s += data[i]
    baris("1 akses acak ke memori (termasuk overhead Python)", (time.perf_counter_ns() - t) / len(idx))
    blok = os.urandom(1024)
    baris("SHA-256 atas 1 KB", median_ns(lambda: hashlib.sha256(blok).digest(), 1000))

    with tempfile.NamedTemporaryFile(dir="/data") as f:
        mb = os.urandom(1_000_000)

        def tulis_fsync_kecil():
            f.write(b"x" * 100)
            f.flush()
            os.fsync(f.fileno())
        baris("tulis 100 byte + fsync ke disk", median_ns(tulis_fsync_kecil, 50), "(durability, B05)")
        t = time.perf_counter_ns()
        for _ in range(64):
            f.write(mb)
        f.flush()
        os.fsync(f.fileno())
        baris("tulis berurutan 1 MB ke disk (rata-rata 64 MB)", (time.perf_counter_ns() - t) / 64)

    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen()

    def gema():
        c, _ = srv.accept()
        while (d := c.recv(64)):
            c.sendall(d)
    threading.Thread(target=gema, daemon=True).start()
    k = socket.create_connection(srv.getsockname())
    k.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    def bolak_balik():
        k.sendall(b"p")
        k.recv(64)
    baris("RTT TCP di dalam satu container (localhost)", median_ns(bolak_balik, 2000))
    url = os.environ.get("LAYANAN_URL", "http://layanan:8080/ping")
    try:
        urllib.request.urlopen(url, timeout=3).read()
        baris("HTTP request ke container lain (koneksi baru)", median_ns(lambda: urllib.request.urlopen(url, timeout=3).read(), 200),
              "(B02)")
        baris("DNS lookup nama service Docker", median_ns(lambda: socket.getaddrinfo("layanan", 8080), 200))
    except OSError:
        print("  (layanan tidak terjangkau; lewati pengukuran antar-container)")


if __name__ == "__main__":
    main()
