"""Layanan keranjang belanja untuk lab B03.

SESSION_STORE menentukan di mana isi keranjang disimpan:
  memori = di memori proses ini saja (stateful)
  redis  = di Redis yang dipakai bersama semua instance (stateless)
NAMA_INSTANCE ikut dikirim di jawaban agar terlihat instance mana yang melayani.
"""
import json
import os
import secrets
import threading
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

STORE = os.environ.get("SESSION_STORE", "memori")
NAMA = os.environ.get("NAMA_INSTANCE", "app")
TTL_DETIK = 30 * 60  # sesi kedaluwarsa setelah 30 menit tanpa aktivitas


class SimpanMemori:
    def __init__(self):
        self.data, self.kunci = {}, threading.Lock()

    def ambil(self, sid):
        with self.kunci:
            return list(self.data.get(sid, []))

    def tambah(self, sid, barang):
        with self.kunci:
            self.data.setdefault(sid, []).append(barang)


class SimpanRedis:
    def __init__(self):
        import redis
        self.r = redis.Redis(host=os.environ.get("REDIS_HOST", "redis"), port=6379, decode_responses=True)

    def ambil(self, sid):
        return self.r.lrange(f"keranjang:{sid}", 0, -1)

    def tambah(self, sid, barang):
        kunci = f"keranjang:{sid}"
        with self.r.pipeline() as p:
            p.rpush(kunci, barang)
            p.expire(kunci, TTL_DETIK)
            p.execute()


simpan = SimpanRedis() if STORE == "redis" else SimpanMemori()


class Handler(BaseHTTPRequestHandler):
    def _sid(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return c["sid"].value if "sid" in c else None

    def _kirim(self, kode, isi, sid_baru=None):
        data = json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        if sid_baru:
            # HttpOnly: tidak bisa dibaca JavaScript. Di produksi tambahkan Secure (hanya HTTPS).
            self.send_header("Set-Cookie", f"sid={sid_baru}; Path=/; HttpOnly; SameSite=Lax")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/health":
            return self._kirim(200, {"status": "ok", "instance": NAMA, "store": STORE})
        if u.path == "/keranjang":
            sid = self._sid()
            return self._kirim(200, {"instance": NAMA, "isi": simpan.ambil(sid) if sid else []})
        self._kirim(404, {"error": "tidak ditemukan"})

    def do_POST(self):
        u = urlparse(self.path)
        if u.path == "/keranjang/tambah":
            barang = parse_qs(u.query).get("barang", ["beras"])[0]
            sid = self._sid()
            baru = None
            if not sid:
                sid = baru = secrets.token_urlsafe(16)  # acak dan sulit ditebak
            simpan.tambah(sid, barang)
            return self._kirim(200, {"instance": NAMA, "isi": simpan.ambil(sid)}, sid_baru=baru)
        self._kirim(404, {"error": "tidak ditemukan"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print(f"{NAMA}: melayani di :8080, session store={STORE}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
