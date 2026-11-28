"""Penyedia email palsu: lambat, kadang gagal, dan mencatat setiap email yang terkirim.

LAMBAT_MS   : waktu kirim per email
GAGAL_PERSEN: peluang gagal (503)
GET /laporan: total email, pesanan unik, dan pesanan yang menerima email lebih dari sekali
"""
import collections
import json
import os
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LAMBAT_MS = int(os.environ.get("LAMBAT_MS", "200"))
GAGAL_PERSEN = float(os.environ.get("GAGAL_PERSEN", "0"))
terkirim, kunci = collections.Counter(), threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def _kirim(self, kode, isi):
        data = json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        pid = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["pesanan_id"]
        time.sleep(LAMBAT_MS / 1000)
        if random.random() * 100 < GAGAL_PERSEN:
            return self._kirim(503, {"error": "penyedia sibuk"})
        with kunci:
            terkirim[pid] += 1
        self._kirim(200, {"ok": True})

    def do_GET(self):
        if self.path == "/reset":
            with kunci:
                terkirim.clear()
        with kunci:
            self._kirim(200, {"email_terkirim": sum(terkirim.values()), "pesanan_unik": len(terkirim),
                              "pesanan_menerima_ganda": sum(1 for v in terkirim.values() if v > 1)})

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 256  # bawaan Python hanya 5: koneksi ke-6 yang datang bersamaan harus mengulang SYN (±1 s)


if __name__ == "__main__":
    Server(("0.0.0.0", 8090), Handler).serve_forever()
