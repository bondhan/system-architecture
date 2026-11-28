"""API checkout untuk lab B11.

MODE=sync  : kirim email konfirmasi langsung di dalam request checkout
MODE=async : taruh tugas "kirim email" ke antrean RabbitMQ, jawab 202 segera
"""
import itertools
import json
import os
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pika

from antrean import sambung, siapkan

MODE = os.environ.get("MODE", "sync")
PENYEDIA = "http://penyedia:8090/kirim"
nomor = itertools.count(1)
# Satu koneksi AMQP dipakai bersama semua thread. pika tidak thread-safe, jadi dijaga kunci.
# Membuka koneksi baru per request mahal (puluhan ms): pakai ulang, seperti connection pool di B02.
kunci_kanal = threading.Lock()
_kanal = None


def terbitkan(body):
    global _kanal
    with kunci_kanal:
        for _ in range(2):
            try:
                if _kanal is None or _kanal.is_closed:
                    _kanal = sambung().channel()
                    _kanal.confirm_delivery()  # broker mengonfirmasi pesan sudah diterima
                _kanal.basic_publish("", "email", body, pika.BasicProperties(delivery_mode=2))  # 2 = persisten
                return
            except pika.exceptions.AMQPError:
                _kanal = None
        raise RuntimeError("broker tidak menerima pesan")


def kirim_email_langsung(pid):
    req = urllib.request.Request(PENYEDIA, data=json.dumps({"pesanan_id": pid}).encode(), method="POST")
    urllib.request.urlopen(req, timeout=5).read()


class Handler(BaseHTTPRequestHandler):
    def _kirim(self, kode, isi):
        data = json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._kirim(200, {"status": "ok", "mode": MODE})

    def do_POST(self):
        if self.path != "/checkout":
            return self._kirim(404, {"error": "tidak ditemukan"})
        pid = f"{os.getpid()}-{next(nomor)}"
        # (di sistem sungguhan: simpan pesanan ke database di sini, B05)
        try:
            if MODE == "async":
                terbitkan(json.dumps({"pesanan_id": pid}).encode())
                return self._kirim(202, {"pesanan_id": pid, "email": "menyusul"})
            kirim_email_langsung(pid)
            return self._kirim(201, {"pesanan_id": pid, "email": "terkirim"})
        except Exception as e:
            return self._kirim(503, {"pesanan_id": pid, "error": f"checkout gagal: {type(e).__name__}"})

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 256  # bawaan Python hanya 5: koneksi ke-6 yang datang bersamaan harus mengulang SYN (±1 s)


if __name__ == "__main__":
    ch = sambung().channel()
    siapkan(ch)
    print(f"api checkout mode={MODE}", flush=True)
    Server(("0.0.0.0", 8080), Handler).serve_forever()
