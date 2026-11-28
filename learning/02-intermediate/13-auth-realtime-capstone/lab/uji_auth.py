"""Uji autentikasi dan otorisasi chat.

Contoh: python uji_auth.py
"""
import asyncio
import base64
import json
import time
import urllib.error

import jwt

from alat_chat import login, sambung
from umum import RAHASIA


async def coba(nama, token, ruang="toko-umum"):
    try:
        async with sambung("chat1", token, ruang) as ws:
            await ws.send("halo")
            balas = json.loads(await asyncio.wait_for(ws.recv(), 3))
            print(f"  {nama:46s} → DITERIMA (pesan dari {balas['dari']})")
    except Exception as e:
        kode = getattr(getattr(e, "rcvd", None), "code", None)
        alasan = getattr(getattr(e, "rcvd", None), "reason", type(e).__name__)
        print(f"  {nama:46s} → DITOLAK ({kode} {alasan})")


async def utama():
    try:
        login("ani", "salah")
    except urllib.error.HTTPError as e:
        print(f"  {'login ani dengan sandi salah':46s} → DITOLAK ({e.code})")
    ani = login("ani", "sandi-ani")
    print(f"  token ani: {ani[:40]}...  isi (bisa dibaca siapa pun): "
          f"{json.loads(base64.urlsafe_b64decode(ani.split('.')[1] + '=='))}")
    await coba("ani, token sah, ruang toko-umum", ani)
    h, p, s = ani.split(".")
    isi = json.loads(base64.urlsafe_b64decode(p + "=="))
    isi["sub"] = "budi"  # ubah isi tanpa tanda tangan baru
    palsu = h + "." + base64.urlsafe_b64encode(json.dumps(isi).encode()).decode().rstrip("=") + "." + s
    await coba("isi token diubah menjadi budi (tanda tangan lama)", palsu)
    tanpa_tt = jwt.encode({"sub": "ani", "exp": int(time.time()) + 60}, key=None, algorithm="none")
    await coba("token tanpa tanda tangan (alg: none)", tanpa_tt)
    await coba("token ditandatangani rahasia lain", jwt.encode({"sub": "ani", "exp": int(time.time()) + 60}, "tebakan", algorithm="HS256"))
    await coba("token kedaluwarsa", jwt.encode({"sub": "ani", "exp": int(time.time()) - 10}, RAHASIA, algorithm="HS256"))
    await coba("citra (sah) masuk ruang 'pengurus'", login("citra", "sandi-citra"), "pengurus")


asyncio.run(utama())
