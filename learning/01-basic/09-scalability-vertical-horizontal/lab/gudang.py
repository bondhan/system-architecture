"""Layanan gudang bersama: melayani SATU request pada satu waktu, GUDANG_MS per request.

Kapasitas maksimumnya 1000 / GUDANG_MS request per detik, berapa pun jumlah instance aplikasi.
Ini mewakili komponen bersama yang tidak ikut diperbanyak, misalnya satu database utama.
"""
import os
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

GUDANG_MS = float(os.environ.get("GUDANG_MS", "8"))


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def do_GET(self):
        if self.path == "/stok":
            time.sleep(GUDANG_MS / 1000)
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *args):
        pass


class Server(HTTPServer):
    request_queue_size = 512


if __name__ == "__main__":
    print(f"gudang: satu jalur kerja, {GUDANG_MS} ms/request, kapasitas ±{1000 / GUDANG_MS:.0f} rps", flush=True)
    Server(("0.0.0.0", 8081), Handler).serve_forever()
