"""Layanan "toko online mini" untuk lab B01.

Sengaja sederhana: hanya library standar Python, tanpa dependensi.
Dua mode (variabel lingkungan MODE):
  single   = melayani satu request pada satu waktu (seperti satu kasir)
  threaded = melayani banyak request bersamaan (seperti banyak kasir)
WORK_MS mensimulasikan lamanya pekerjaan per request (query DB, dsb).
"""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer

MODE = os.environ.get("MODE", "single")
WORK_MS = int(os.environ.get("WORK_MS", "50"))
PORT = int(os.environ.get("PORT", "8080"))

PRODUK = [
    {"id": 1, "nama": "Beras 5 kg", "harga": 68000},
    {"id": 2, "nama": "Minyak goreng 2 L", "harga": 38000},
    {"id": 3, "nama": "Telur 1 kg", "harga": 29000},
]

_lock = threading.Lock()
_total = 0


class Handler(BaseHTTPRequestHandler):
    def _kirim(self, kode, isi):
        data = json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        global _total
        if self.path == "/health":
            return self._kirim(200, {"status": "ok", "mode": MODE, "work_ms": WORK_MS})
        if self.path == "/produk":
            time.sleep(WORK_MS / 1000)  # simulasi pekerjaan
            with _lock:
                _total += 1
            return self._kirim(200, PRODUK)
        if self.path == "/stats":
            with _lock:
                return self._kirim(200, {"total_request_produk": _total})
        self._kirim(404, {"error": "tidak ditemukan"})

    def log_message(self, *args):  # diam; log per request mengganggu pengukuran
        pass


class AntreanPanjang(HTTPServer):
    request_queue_size = 128  # antre, jangan langsung menolak koneksi


class AntreanPanjangThreaded(ThreadingHTTPServer):
    request_queue_size = 128


if __name__ == "__main__":
    kelas = AntreanPanjangThreaded if MODE == "threaded" else AntreanPanjang
    print(f"melayani di :{PORT} mode={MODE} work_ms={WORK_MS}", flush=True)
    kelas(("0.0.0.0", PORT), Handler).serve_forever()
