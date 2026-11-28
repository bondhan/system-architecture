"""Layanan halaman produk untuk lab B07.

CACHE   : tidak | aside      (cache-aside dengan Redis)
TTL     : masa berlaku entri cache, detik
LINDUNG : tidak | kunci      (cegah cache stampede: hanya satu request yang mengisi ulang)
DB_MS   : simulasi query mahal di database (pg_sleep)
"""
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import redis
from psycopg_pool import ConnectionPool

CACHE = os.environ.get("CACHE", "tidak")
TTL = int(os.environ.get("TTL", "30"))
LINDUNG = os.environ.get("LINDUNG", "tidak")
DB_MS = int(os.environ.get("DB_MS", "20"))

pool = ConnectionPool(f"host=db user=lab dbname=toko password={os.environ.get('POSTGRES_PASSWORD', 'lab')}",
                      min_size=4, max_size=30, kwargs={"autocommit": True})
r = redis.Redis(host="redis", decode_responses=True)
hitung = {"hit": 0, "miss": 0, "db": 0}
kunci_hitung = threading.Lock()


def tambah(nama):
    with kunci_hitung:
        hitung[nama] += 1


def dari_db(pid):
    tambah("db")
    with pool.connection() as c:
        row = c.execute("SELECT id, nama, harga, pg_sleep(%s) FROM produk WHERE id = %s",
                        (DB_MS / 1000, pid)).fetchone()
    return {"id": row[0], "nama": row[1], "harga": row[2]} if row else None


def ambil_produk(pid):
    if CACHE != "aside":
        return dari_db(pid), "tanpa-cache"
    kunci = f"produk:{pid}"
    isi = r.get(kunci)
    if isi is not None:
        tambah("hit")
        return json.loads(isi), "hit"
    tambah("miss")
    if LINDUNG == "kunci":
        # Hanya pemegang kunci yang boleh ke database; yang lain menunggu sebentar lalu membaca cache.
        if not r.set(f"isi:{kunci}", "1", nx=True, ex=5):
            for _ in range(50):
                time.sleep(0.01)
                isi = r.get(kunci)
                if isi is not None:
                    return json.loads(isi), "tunggu-lalu-hit"
    data = dari_db(pid)
    if data:
        r.set(kunci, json.dumps(data), ex=TTL)
    if LINDUNG == "kunci":
        r.delete(f"isi:{kunci}")
    return data, "miss"


class Handler(BaseHTTPRequestHandler):
    def _kirim(self, kode, isi, header=None):
        data = json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        for k, v in (header or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            return self._kirim(200, {"status": "ok", "cache": CACHE, "ttl": TTL, "lindung": LINDUNG})
        if self.path == "/stats":
            with kunci_hitung:
                return self._kirim(200, dict(hitung))
        if self.path.startswith("/produk/"):
            data, asal = ambil_produk(int(self.path.rsplit("/", 1)[1]))
            if data is None:
                return self._kirim(404, {"error": "tidak ditemukan"})
            return self._kirim(200, data, {"X-Cache": asal})
        self._kirim(404, {"error": "tidak ditemukan"})

    def do_PUT(self):
        """Ubah harga. Dengan HAPUS_SAAT_TULIS=ya, entri cache langsung dihapus (invalidasi)."""
        if self.path.startswith("/produk/"):
            pid = int(self.path.rsplit("/", 1)[1])
            harga = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["harga"]
            with pool.connection() as c:
                c.execute("UPDATE produk SET harga = %s WHERE id = %s", (harga, pid))
            if os.environ.get("HAPUS_SAAT_TULIS", "tidak") == "ya":
                r.delete(f"produk:{pid}")
            return self._kirim(200, {"id": pid, "harga": harga})
        self._kirim(404, {"error": "tidak ditemukan"})

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 256


if __name__ == "__main__":
    with pool.connection() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS produk (id int PRIMARY KEY, nama text NOT NULL, harga int NOT NULL);
                     INSERT INTO produk SELECT g, 'Produk ' || g, 10000 + g FROM generate_series(1, 1000) g
                     ON CONFLICT DO NOTHING""")
    print(f"cache={CACHE} ttl={TTL} lindung={LINDUNG} db_ms={DB_MS}", flush=True)
    Server(("0.0.0.0", 8080), Handler).serve_forever()
