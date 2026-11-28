"""Budi terputus 2 detik; selama itu Ani mengirim 10 pesan. Budi tersambung ulang. Berapa yang ia dapat?

Contoh: python uji_putus.py
"""
import asyncio
import json

from alat_chat import login, sambung


async def kumpulkan(ws, hasil, batas=1.0):
    try:
        while True:
            m = json.loads(await asyncio.wait_for(ws.recv(), batas))
            if m["dari"] == "ani":
                hasil.append(m)  # termasuk kemungkinan duplikat; dihitung terpisah di bawah
    except asyncio.TimeoutError:
        pass


async def utama():
    ta, tb = login("ani", "sandi-ani"), login("budi", "sandi-budi")
    diterima = []
    async with sambung("chat1", ta) as ani:
        async with sambung("chat2", tb) as budi:
            await asyncio.sleep(0.3)
            for i in range(5):
                await ani.send(f"sebelum putus {i}")
            await kumpulkan(budi, diterima)
        terakhir = diterima[-1].get("id") if diterima else None
        print(f"Budi menerima {len(diterima)} pesan, lalu terputus (ID terakhir: {terakhir})")
        for i in range(10):
            await ani.send(f"saat putus {i}")
        await asyncio.sleep(2)
        async with sambung("chat2", tb, sejak=terakhir) as budi:
            for i in range(5):
                await ani.send(f"setelah sambung {i}")
            sebelum = len(diterima)
            await kumpulkan(budi, diterima)
    unik = {m["teks"] for m in diterima}  # di aplikasi sungguhan: bandingkan ID pesan
    print(f"setelah tersambung ulang, Budi menerima {len(diterima) - sebelum} pesan; total diterima {len(diterima)}, "
          f"unik {len(unik)} dari 20 → hilang {20 - len(unik)}, duplikat {len(diterima) - len(unik)}")


asyncio.run(utama())
