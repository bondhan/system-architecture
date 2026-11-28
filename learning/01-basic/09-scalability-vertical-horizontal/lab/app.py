"""Instance aplikasi untuk lab B09.

Setiap request: kerja CPU sekitar CPU_MS milidetik (menghitung hash berulang, bukan tidur),
lalu memanggil layanan "gudang" yang dipakai bersama semua instance.
Python menjalankan kode CPU di satu inti per proses (GIL), jadi satu instance = satu inti efektif.
"""
import hashlib
import os
import socket
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CPU_MS = float(os.environ.get("CPU_MS", "10"))
GUDANG = os.environ.get("GUDANG_URL", "http://gudang:8081/stok")
NAMA = socket.gethostname()


def kerja_cpu(ms):
    batas = time.thread_time() + ms / 1000  # hitung waktu CPU, bukan waktu jam
    x = b"toko"
    while time.thread_time() < batas:
        x = hashlib.sha256(x).digest()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            body = b"ok"
        elif self.path == "/halaman":
            kerja_cpu(CPU_MS)
            with urllib.request.urlopen(GUDANG, timeout=10) as r:
                r.read()
            body = NAMA.encode()
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("X-Instance", NAMA)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 512


if __name__ == "__main__":
    Server(("0.0.0.0", 8080), Handler).serve_forever()
