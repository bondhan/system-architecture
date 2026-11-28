"""URL shortener untuk capstone B12, dengan log terstruktur, metrik Prometheus, dan health check.

POST /v1/tautan {"url": "https://..."}  -> 201 {"kode": "...", "pendek": "http://localhost:8080/<kode>"}
GET  /<kode>                            -> 302 ke URL asli (cache-aside Redis, B07)
GET  /health                            -> proses hidup (liveness)
GET  /ready                             -> siap melayani: database terjangkau (readiness)
Metrik Prometheus di port 9100.
"""
import json
import os
import re
import secrets
import socket
import string
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import psycopg
import redis
from prometheus_client import Counter, Gauge, Histogram, start_http_server
from psycopg_pool import ConnectionPool

NAMA = os.environ.get("NAMA", socket.gethostname())
BASIS = os.environ.get("BASIS_URL", "http://localhost:8080")
TTL = int(os.environ.get("TTL", "3600"))
HURUF = string.ascii_letters + string.digits  # base62
PANJANG_KODE = 7                              # 62^7 ≈ 3,5 triliun (B10)
POLA_KODE = re.compile(r"^/[A-Za-z0-9]{7}$")

pool = ConnectionPool(f"host=db user=lab dbname=pendek password={os.environ.get('POSTGRES_PASSWORD', 'lab')}",
                      min_size=2, max_size=20, timeout=2, kwargs={"autocommit": True})
r = redis.Redis(host="redis", socket_timeout=0.05, socket_connect_timeout=0.05, decode_responses=True)

REQ = Counter("http_requests_total", "Jumlah request", ["endpoint", "status"])
LAT = Histogram("http_request_duration_seconds", "Durasi request", ["endpoint"],
                buckets=(.001, .0025, .005, .01, .025, .05, .1, .25, .5, 1, 2.5))
SEDANG = Gauge("http_in_flight_requests", "Request yang sedang diproses")
CACHE = Counter("cache_lookups_total", "Hasil pencarian cache", ["hasil"])


def log(level, pesan, **kolom):
    print(json.dumps({"waktu": time.strftime("%Y-%m-%dT%H:%M:%S"), "level": level, "instance": NAMA,
                      "pesan": pesan, **kolom}), flush=True)


def url_sah(url):
    """Hanya http/https, panjang wajar. Menolak javascript:, file:, dan sejenisnya."""
    if not isinstance(url, str) or len(url) > 2048:
        return False
    u = urlparse(url)
    return u.scheme in ("http", "https") and bool(u.netloc)


def simpan(url):
    for _ in range(5):  # kode acak bisa bertabrakan (B10): coba lagi dengan kode baru
        kode = "".join(secrets.choice(HURUF) for _ in range(PANJANG_KODE))
        with pool.connection() as c:
            if c.execute("INSERT INTO tautan (kode, url) VALUES (%s, %s) ON CONFLICT DO NOTHING RETURNING kode",
                         (kode, url)).fetchone():
                return kode
    raise RuntimeError("gagal membuat kode unik")


def cari(kode):
    try:
        url = r.get(f"t:{kode}")
        if url:
            CACHE.labels("hit").inc()
            return url
        CACHE.labels("miss").inc()
    except redis.RedisError:
        CACHE.labels("error").inc()  # Redis bermasalah: anggap miss, tetap layani dari database (B07)
        url = None
    with pool.connection() as c:
        row = c.execute("SELECT url FROM tautan WHERE kode = %s", (kode,)).fetchone()
    if row:
        try:
            r.set(f"t:{kode}", row[0], ex=TTL)
        except redis.RedisError:
            pass
    return row[0] if row else None


class Handler(BaseHTTPRequestHandler):
    def _jawab(self, kode, isi=None, header=None):
        data = json.dumps(isi).encode() if isi is not None else b""
        self.send_response(kode)
        for k, v in (header or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        self.status = kode

    def _ukur(self, endpoint, fungsi):
        rid = self.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        t = time.perf_counter()
        SEDANG.inc()
        self.status = 500
        try:
            fungsi()
        except (psycopg.Error, RuntimeError, OSError) as e:
            log("error", "request gagal", endpoint=endpoint, request_id=rid, error=type(e).__name__)
            self._jawab(503, {"error": "layanan sedang bermasalah", "request_id": rid})
        finally:
            dt = time.perf_counter() - t
            SEDANG.dec()
            REQ.labels(endpoint, str(self.status)).inc()
            LAT.labels(endpoint).observe(dt)
            if dt > 0.2:
                log("warning", "request lambat", endpoint=endpoint, request_id=rid, ms=round(dt * 1000))

    def do_GET(self):
        if self.path == "/health":
            return self._jawab(200, {"status": "hidup", "instance": NAMA})
        if self.path == "/ready":
            def siap():
                with pool.connection(timeout=1) as c:
                    c.execute("SELECT 1")
                self._jawab(200, {"status": "siap", "instance": NAMA})
            return self._ukur("ready", siap)
        if POLA_KODE.match(self.path):
            def alihkan():
                url = cari(self.path[1:])
                if url:
                    self._jawab(302, header={"Location": url, "X-Instance": NAMA})
                else:
                    self._jawab(404, {"error": "kode tidak ditemukan"})
            return self._ukur("alihkan", alihkan)
        self._jawab(404, {"error": "tidak ditemukan"})

    def do_POST(self):
        if self.path != "/v1/tautan":
            return self._jawab(404, {"error": "tidak ditemukan"})

        def buat():
            try:
                body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 4096)))
            except (ValueError, TypeError):
                return self._jawab(400, {"error": "body harus JSON"})
            if not url_sah(body.get("url")):
                return self._jawab(422, {"error": "url harus http/https dan maks. 2048 karakter"})
            kode = simpan(body["url"])
            self._jawab(201, {"kode": kode, "pendek": f"{BASIS}/{kode}"}, {"Location": f"/{kode}"})
        self._ukur("buat", buat)

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 256


if __name__ == "__main__":
    for _ in range(30):
        try:
            with pool.connection() as c:
                c.execute("CREATE TABLE IF NOT EXISTS tautan (kode text PRIMARY KEY, url text NOT NULL, "
                          "dibuat timestamptz NOT NULL DEFAULT now())")
            break
        except psycopg.Error:
            time.sleep(1)
    start_http_server(9100)
    log("info", "siap melayani", port=8080, metrik=9100)
    Server(("0.0.0.0", 8080), Handler).serve_forever()
