"""Server origin: menyajikan gambar dari object storage, dengan header Cache-Control.

GET /gambar/<nama>          → isi objek (Cache-Control: public, max-age=MAX_AGE)
GET /url-unggah?nama=...    → presigned URL untuk PUT langsung ke object storage
GET /url-lihat?nama=...     → presigned URL berumur 10 detik untuk GET langsung
"""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from botocore.exceptions import ClientError

import s3

MAX_AGE = int(os.environ.get("MAX_AGE", "60"))
hit_origin = [0]


class H(BaseHTTPRequestHandler):
    def _kirim(self, kode, body, jenis="application/json", header=None):
        self.send_response(kode)
        self.send_header("Content-Type", jenis)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (header or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/health":
            return self._kirim(200, b"ok", "text/plain")
        if u.path == "/stats":
            return self._kirim(200, json.dumps({"request_ke_origin": hit_origin[0]}).encode())
        if u.path == "/url-unggah":
            return self._kirim(200, json.dumps({"url": s3.url_unggah(q["nama"][0])}).encode())
        if u.path == "/url-lihat":
            return self._kirim(200, json.dumps({"url": s3.url_lihat(q["nama"][0])}).encode())
        if u.path.startswith("/gambar/"):
            hit_origin[0] += 1
            try:
                data = s3.baca(u.path.removeprefix("/gambar/"))
            except ClientError:
                return self._kirim(404, b'{"error":"tidak ditemukan"}')
            time.sleep(0.02)  # kerja origin (mis. cek izin, ubah ukuran)
            return self._kirim(200, data, "image/jpeg", {"Cache-Control": f"public, max-age={MAX_AGE}"})
        self._kirim(404, b"{}")

    def log_message(self, *a):
        pass


class S(ThreadingHTTPServer):
    request_queue_size = 256


if __name__ == "__main__":
    s3.siapkan()
    S(("0.0.0.0", 8080), H).serve_forever()
