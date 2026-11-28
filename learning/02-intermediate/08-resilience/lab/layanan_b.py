"""Service B (misalnya katalog harga) yang perilakunya bisa diubah saat berjalan.

POST /atur {"lambat_ms": 2000, "gagal_persen": 50}  → ubah perilaku
GET  /data                                           → dilayani dengan perilaku saat ini
GET  /stats                                          → jumlah request yang DITERIMA (untuk melihat badai retry)
"""
import json
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

atur = {"lambat_ms": 10, "gagal_persen": 0}
terima, kunci = [0], threading.Lock()


class H(BaseHTTPRequestHandler):
    def _kirim(self, kode, isi):
        d = json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header("Content-Length", str(len(d)))
        self.end_headers()
        self.wfile.write(d)

    def do_GET(self):
        if self.path == "/stats":
            return self._kirim(200, {"diterima": terima[0], **atur})
        with kunci:
            terima[0] += 1
        time.sleep(atur["lambat_ms"] / 1000)
        if random.random() * 100 < atur["gagal_persen"]:
            return self._kirim(503, {"error": "B gagal"})
        self._kirim(200, {"harga": 10000})

    def do_POST(self):
        atur.update(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self._kirim(200, atur)

    def log_message(self, *a):
        pass


class S(ThreadingHTTPServer):
    request_queue_size = 512


if __name__ == "__main__":
    S(("0.0.0.0", 8081), H).serve_forever()
