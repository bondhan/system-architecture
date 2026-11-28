"""Server chat untuk lab I13: login (HTTP :8081) dan WebSocket (:8080).

MODE (env):
  lokal  : pesan hanya diteruskan ke klien yang tersambung ke instance YANG SAMA
  pubsub : pesan diterbitkan ke Redis Pub/Sub, setiap instance meneruskan ke kliennya (tanpa riwayat)
  stream : pesan disimpan di Redis Stream; klien yang tersambung ulang meminta pesan sejak ID terakhir
"""
import asyncio
import json
import os
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import jwt
import redis.asyncio as aioredis
from websockets.asyncio.server import serve

from umum import ANGGOTA, PENGGUNA, RAHASIA

MODE = os.environ.get("MODE", "pubsub")
NAMA = os.environ.get("NAMA", socket.gethostname())
UMUR_TOKEN = int(os.environ.get("UMUR_TOKEN", "900"))
r = aioredis.Redis(host="redis", decode_responses=True)
klien = {}  # ruang -> set koneksi di instance ini


# ---------- autentikasi: login menghasilkan JWT ----------
class Login(BaseHTTPRequestHandler):
    def do_POST(self):
        d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if PENGGUNA.get(d.get("nama")) != d.get("sandi"):
            kode, isi = 401, {"error": "nama atau sandi salah"}
        else:
            token = jwt.encode({"sub": d["nama"], "exp": int(time.time()) + UMUR_TOKEN}, RAHASIA, algorithm="HS256")
            kode, isi = 200, {"token": token}
        b = json.dumps(isi).encode()
        self.send_response(kode)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def log_message(self, *a):
        pass


def periksa(token):
    """Autentikasi: tanda tangan dan umur token. Mengembalikan nama pengguna atau melempar error."""
    return jwt.decode(token, RAHASIA, algorithms=["HS256"])["sub"]  # algorithms WAJIB ditentukan


# ---------- WebSocket ----------
async def kirim_lokal(ruang, pesan):
    for ws in list(klien.get(ruang, ())):
        try:
            await ws.send(pesan)
        except Exception:
            pass


async def tangani(ws):
    q = parse_qs(urlparse(ws.request.path).query)
    try:
        pengguna = periksa(q.get("token", [""])[0])
    except jwt.ExpiredSignatureError:
        return await ws.close(4001, "token kedaluwarsa")
    except jwt.InvalidTokenError:
        return await ws.close(4001, "token tidak sah")
    ruang = q.get("ruang", ["toko-umum"])[0]
    if pengguna not in ANGGOTA.get(ruang, set()):  # otorisasi: anggota ruang ini?
        return await ws.close(4003, "bukan anggota ruang")
    klien.setdefault(ruang, set()).add(ws)
    try:
        if MODE == "stream" and "sejak" in q:  # kirim pesan yang terlewat sejak ID terakhir yang diterima klien
            for pid, f in await r.xrange(f"ruang:{ruang}", min=f"({q['sejak'][0]}"):
                await ws.send(json.dumps({**f, "t": float(f["t"]), "id": pid, "ulang": True}))
        async for teks in ws:
            pesan = {"dari": pengguna, "teks": teks[:500], "t": time.time(), "lewat": NAMA}
            if MODE == "lokal":
                await kirim_lokal(ruang, json.dumps(pesan))
            elif MODE == "pubsub":  # fire-and-forget: yang tidak tersambung saat ini tidak akan menerimanya
                await r.publish(f"ruang:{ruang}", json.dumps(pesan))
            else:  # simpan dulu di stream (punya ID terurut), baru siarkan
                pesan["id"] = await r.xadd(f"ruang:{ruang}", {k: str(v) for k, v in pesan.items()}, maxlen=10000)
                await r.publish(f"ruang:{ruang}", json.dumps(pesan))
    finally:
        klien[ruang].discard(ws)


async def dengar_redis():
    if MODE == "lokal":
        return
    ps = r.pubsub()
    await ps.psubscribe("ruang:*")
    async for m in ps.listen():
        if m["type"] == "pmessage":
            await kirim_lokal(m["channel"].split(":", 1)[1], m["data"])


async def utama():
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", 8081), Login).serve_forever, daemon=True).start()
    asyncio.create_task(dengar_redis())
    async with serve(tangani, "0.0.0.0", 8080):
        print(f"{NAMA}: chat mode={MODE}", flush=True)
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(utama())
