"""Toko dengan dua modul: pesanan dan stok. Satu basis kode, tiga cara menjalankan (PERAN):

  monolit : satu proses; /checkout memanggil modul stok sebagai fungsi biasa, satu transaksi database
  pesanan : service pesanan; /checkout menyimpan pesanan lalu memanggil service stok lewat HTTP
  stok    : service stok; POST /kurangi mengurangi stok di database miliknya sendiri
Modul stok dan pesanan tidak saling membaca tabel milik yang lain (batas modul dijaga di kode).
"""
import json
import os
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from psycopg_pool import ConnectionPool

PERAN = os.environ.get("PERAN", "monolit")
DB = {"monolit": "monolit", "pesanan": "pesanan_db", "stok": "stok_db"}[PERAN]
LAMBAT_MS = int(os.environ.get("STOK_LAMBAT_MS", "0"))
pool = ConnectionPool(f"host=db user=lab dbname={DB} password={os.environ.get('POSTGRES_PASSWORD', 'lab')}",
                      min_size=2, max_size=20, kwargs={"autocommit": False})


class StokHabis(Exception):
    pass


# ---------- modul stok ----------
def stok_siapkan(c):
    c.execute("CREATE TABLE IF NOT EXISTS stok (barang int PRIMARY KEY, sisa int NOT NULL CHECK (sisa >= 0))")
    c.execute("INSERT INTO stok VALUES (1, 1000000) ON CONFLICT DO NOTHING")


def stok_kurangi(c, barang, jumlah):
    time.sleep(LAMBAT_MS / 1000)
    if not c.execute("UPDATE stok SET sisa = sisa - %s WHERE barang = %s AND sisa >= %s RETURNING sisa",
                     (jumlah, barang, jumlah)).fetchone():
        raise StokHabis()


# ---------- modul pesanan ----------
def pesanan_siapkan(c):
    c.execute("CREATE TABLE IF NOT EXISTS pesanan (id bigserial PRIMARY KEY, barang int NOT NULL, jumlah int NOT NULL)")


def pesanan_buat(c, barang, jumlah):
    return c.execute("INSERT INTO pesanan (barang, jumlah) VALUES (%s, %s) RETURNING id", (barang, jumlah)).fetchone()[0]


def checkout(barang, jumlah):
    if PERAN == "monolit":
        with pool.connection() as c:  # satu transaksi: dua-duanya terjadi, atau tidak sama sekali
            pid = pesanan_buat(c, barang, jumlah)
            stok_kurangi(c, barang, jumlah)
        return pid
    with pool.connection() as c:  # service pesanan: transaksi lokal di databasenya sendiri
        pid = pesanan_buat(c, barang, jumlah)
    req = urllib.request.Request("http://stok:8080/kurangi", method="POST",
                                 data=json.dumps({"barang": barang, "jumlah": jumlah}).encode())
    urllib.request.urlopen(req, timeout=2).read()  # kalau ini gagal, pesanan SUDAH tersimpan
    return pid


class Handler(BaseHTTPRequestHandler):
    def _kirim(self, kode, isi):
        data = json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/health":
            return self._kirim(200, {"peran": PERAN})
        if self.path == "/hitung":
            with pool.connection() as c:
                isi = {}
                if PERAN in ("monolit", "pesanan"):
                    isi["pesanan"] = c.execute("SELECT coalesce(sum(jumlah), 0) FROM pesanan").fetchone()[0]
                if PERAN in ("monolit", "stok"):
                    isi["terjual"] = 1000000 - c.execute("SELECT sisa FROM stok WHERE barang = 1").fetchone()[0]
            return self._kirim(200, isi)
        self._kirim(404, {"error": "tidak ditemukan"})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        try:
            if self.path in ("/checkout", "/api/pesanan/checkout") and PERAN != "stok":
                return self._kirim(201, {"pesanan": checkout(body.get("barang", 1), body.get("jumlah", 1))})
            if self.path == "/kurangi" and PERAN == "stok":
                with pool.connection() as c:
                    stok_kurangi(c, body["barang"], body["jumlah"])
                return self._kirim(200, {"ok": True})
        except StokHabis:
            return self._kirim(409, {"error": "stok habis"})
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            return self._kirim(503, {"error": f"service stok gagal: {type(e).__name__}"})
        self._kirim(404, {"error": "tidak ditemukan"})

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 256


if __name__ == "__main__":
    with pool.connection() as c:
        if PERAN in ("monolit", "stok"):
            stok_siapkan(c)
        if PERAN in ("monolit", "pesanan"):
            pesanan_siapkan(c)
    print(f"peran={PERAN} database={DB}", flush=True)
    Server(("0.0.0.0", 8080), Handler).serve_forever()
