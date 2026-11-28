"""Aplikasi toko kecil untuk lab I12 (Kubernetes).

GET /          → {"versi": ..., "pod": ...}
GET /healthz   → liveness: proses masih hidup?
GET /readyz    → readiness: siap menerima trafik? (gagal bila RUSAK=ya, atau selama SIAP_DETIK pertama)
GET /crash     → proses mati mendadak (meniru bug)
GET /bakar?ms= → bakar CPU selama ms milidetik (untuk mencoba autoscaling)
"""
import hashlib
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

VERSI = os.environ.get("VERSI", "v1")
RUSAK = os.environ.get("RUSAK", "tidak") == "ya"
SIAP_DETIK = float(os.environ.get("SIAP_DETIK", "3"))  # meniru waktu pemanasan (koneksi DB, cache)
MULAI = time.monotonic()
POD = socket.gethostname()


class H(BaseHTTPRequestHandler):
    def _kirim(self, kode, isi):
        d = json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(d)))
        self.end_headers()
        self.wfile.write(d)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/healthz":
            return self._kirim(200, {"hidup": True})
        if u.path == "/readyz":
            siap = not RUSAK and time.monotonic() - MULAI > SIAP_DETIK
            return self._kirim(200 if siap else 503, {"siap": siap})
        if u.path == "/crash":
            os._exit(1)
        if u.path == "/bakar":
            batas = time.thread_time() + int(parse_qs(u.query).get("ms", ["100"])[0]) / 1000
            x = b"k8s"
            while time.thread_time() < batas:
                x = hashlib.sha256(x).digest()
        self._kirim(200, {"versi": VERSI, "pod": POD})

    def log_message(self, *a):
        pass


class S(ThreadingHTTPServer):
    request_queue_size = 256


if __name__ == "__main__":
    print(f"{POD} versi={VERSI} rusak={RUSAK}", flush=True)
    S(("0.0.0.0", 8080), H).serve_forever()
