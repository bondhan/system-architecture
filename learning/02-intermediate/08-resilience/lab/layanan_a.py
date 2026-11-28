"""Service A: halaman produk yang memanggil service B. Strategi ketahanan dipilih lewat env STRATEGI.

STRATEGI : polos | timeout | retry | backoff | breaker
  polos   : tanpa timeout (menunggu selama apa pun), tanpa retry
  timeout : timeout 300 ms
  retry   : timeout 300 ms + 3 kali coba ulang LANGSUNG
  backoff : timeout 300 ms + 3 kali coba ulang dengan jeda eksponensial + full jitter
  breaker : timeout 300 ms + circuit breaker (terbuka setelah 5 kegagalan beruntun, coba lagi setelah 2 s)
BULKHEAD : ya → /produk dan /ringan punya kolam slot sendiri (10 + 10); tidak → berbagi 20 slot
Slot habis: request menunggu maks. 1 s, lalu ditolak 503 (load shedding).
"""
import json
import os
import random
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STRATEGI = os.environ.get("STRATEGI", "polos")
BULKHEAD = os.environ.get("BULKHEAD", "tidak") == "ya"
bersama = threading.BoundedSemaphore(20)
kolam = {"produk": threading.BoundedSemaphore(10), "ringan": threading.BoundedSemaphore(10)} if BULKHEAD else \
        {"produk": bersama, "ringan": bersama}


class Breaker:
    def __init__(self, ambang=5, jeda=2.0):
        self.ambang, self.jeda, self.gagal, self.buka_sampai, self.kunci = ambang, jeda, 0, 0.0, threading.Lock()

    def izinkan(self):
        return time.monotonic() >= self.buka_sampai  # terbuka: tolak langsung tanpa memanggil B

    def catat(self, ok):
        with self.kunci:
            if ok:
                self.gagal = 0
            else:
                self.gagal += 1
                if self.gagal >= self.ambang:
                    self.buka_sampai, self.gagal = time.monotonic() + self.jeda, 0


breaker = Breaker()


def panggil_b():
    with urllib.request.urlopen("http://b:8081/data", timeout=None if STRATEGI == "polos" else 0.3) as r:
        return json.loads(r.read())


def ambil_harga():
    if STRATEGI == "breaker":
        if not breaker.izinkan():
            raise RuntimeError("circuit terbuka")
        try:
            hasil = panggil_b()
            breaker.catat(True)
            return hasil
        except Exception:
            breaker.catat(False)
            raise
    percobaan = 4 if STRATEGI in ("retry", "backoff") else 1
    for i in range(percobaan):
        try:
            return panggil_b()
        except Exception:
            if i == percobaan - 1:
                raise
            if STRATEGI == "backoff":
                time.sleep(random.uniform(0, 0.05 * 2 ** i))  # full jitter: acak 0..(50 ms × 2^i)


class H(BaseHTTPRequestHandler):
    def _kirim(self, kode, isi):
        d = json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header("Content-Length", str(len(d)))
        self.end_headers()
        self.wfile.write(d)

    def do_GET(self):
        if self.path == "/health":
            return self._kirim(200, {"strategi": STRATEGI, "bulkhead": BULKHEAD})
        nama = "produk" if self.path == "/produk" else "ringan"
        slot = kolam[nama]
        if not slot.acquire(timeout=1):
            return self._kirim(503, {"error": "sibuk, coba lagi nanti"})  # load shedding
        try:
            if nama == "ringan":
                time.sleep(0.005)
                return self._kirim(200, {"ok": True})
            try:
                return self._kirim(200, ambil_harga())
            except Exception as e:
                return self._kirim(503, {"error": type(e).__name__})
        finally:
            slot.release()

    def log_message(self, *a):
        pass


class S(ThreadingHTTPServer):
    request_queue_size = 512


if __name__ == "__main__":
    print(f"A strategi={STRATEGI} bulkhead={BULKHEAD}", flush=True)
    S(("0.0.0.0", 8080), H).serve_forever()
