"""Fungsi klien bersama untuk skrip uji lab I13."""
import json
import urllib.request

from websockets.asyncio.client import connect


def login(nama, sandi, host="chat1"):
    req = urllib.request.Request(f"http://{host}:8081/login", method="POST",
                                 data=json.dumps({"nama": nama, "sandi": sandi}).encode())
    return json.loads(urllib.request.urlopen(req, timeout=5).read())["token"]


def sambung(host, token, ruang="toko-umum", sejak=None):
    url = f"ws://{host}:8080/ws?token={token}&ruang={ruang}" + (f"&sejak={sejak}" if sejak else "")
    return connect(url, open_timeout=5)
