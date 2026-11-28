"""API dengan pembatas laju. ALGO = memori | fixed | naif | sliding | token. BATAS per JENDELA detik per klien."""
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import redis

from pembatas import Pembatas

ALGO = os.environ.get("ALGO", "fixed")
BATAS = int(os.environ.get("BATAS", "10"))
JENDELA = float(os.environ.get("JENDELA", "1"))
p = Pembatas(ALGO, redis.Redis(host="redis") if ALGO != "memori" else None, BATAS, JENDELA)
NAMA = socket.gethostname()


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            kode, isi, header = 200, {"algo": ALGO}, {}
        else:
            # Kunci klien: header X-Klien (lab). Di produksi: ID akun/kunci API, atau IP bila tidak login.
            klien = self.headers.get("X-Klien", self.client_address[0])
            if p.boleh(klien):
                kode, isi, header = 200, {"ok": True, "instance": NAMA}, {"X-RateLimit-Limit": str(BATAS)}
            else:
                kode, isi, header = 429, {"error": "terlalu banyak request"}, {"Retry-After": str(max(1, int(JENDELA)))}
        d = json.dumps(isi).encode()
        self.send_response(kode)
        for k, v in header.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(d)))
        self.end_headers()
        self.wfile.write(d)

    def log_message(self, *a):
        pass


class S(ThreadingHTTPServer):
    request_queue_size = 512


if __name__ == "__main__":
    print(f"api algo={ALGO} batas={BATAS}/{JENDELA}s", flush=True)
    S(("0.0.0.0", 8080), H).serve_forever()
